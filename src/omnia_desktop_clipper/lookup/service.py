"""Run lookups off the Qt main thread and deliver the result back on it.

A lookup is a blocking HTTP round-trip to Anki. Doing it inline would freeze the overlay and the
panel, so every request runs on a throwaway daemon thread and comes back through a queued Qt
signal (the same pattern the hotkeys already use).

Three behaviours matter beyond "don't block":

* **Generation guard.** Selecting a second word while the first request is in flight must never
  render the first word's card. Each request carries a generation number and stale replies are
  dropped (see :class:`~omnia_desktop_clipper.lookup.generation_guard.GenerationGuard`).
* **Probe vs full lookup.** The overlay asks for a cheap "does this exist, and how many?" before
  the user clicks; the panel asks for the whole thing. Both share one client and one guard.
* **Regeneration.** The same service, a different route: slow, mutating, and answered
  field by field. It gets its own guard, because several fields regenerating at once are all
  still wanted — what makes them stale is a lookup for ANOTHER word, not each other.
* **Phrase checking.** A third route, and the one with the sharpest staleness rule: the
  register toggle re-asks for the SAME phrase, so two answers for one selection can be in
  flight at once. Only the latest is wanted, which is what its own guard is for.
* **Translation.** The same rule as a check (its language picker re-asks for the same text), so
  both run through :meth:`LookupService._ask_latest`, each with its own guard and signals.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

from .features import ClipperFeatures, FeaturesClient
from .generation_guard import GenerationGuard
from .phrase_check import CheckClient, CheckError
from .regeneration import GenerateClient, GenerateError
from .search import LookupClient, LookupUnavailableError, LookupView
from .translation import TranslateClient, TranslateError


class LookupService(QObject):
    """Threaded front end to :class:`~omnia_desktop_clipper.lookup.search.LookupClient`."""

    # (word, view) — a completed lookup, on the Qt main thread.
    finished = pyqtSignal(str, object)
    # (word, message) — the lookup could not run.
    failed = pyqtSignal(str, str)
    # (word, count) — a cheap existence probe for the overlay hint; count -1 means "unknown".
    probed = pyqtSignal(str, int)
    # (note_id, GenerateOutcome) — a completed regeneration, on the Qt main thread.
    #
    # ``qint64``, NOT a bare ``int``. PyQt maps a bare ``int`` to a 32-bit C++ ``int``, and an
    # Anki note id is the note's creation time in MILLISECONDS — 13 digits, far past
    # 2147483647. Emitting one through an ``int`` slot raises OverflowError on the worker
    # thread, outside ``work()``'s try, so the thread dies, the answer never arrives, and the
    # field spins forever over a note Anki has in fact already regenerated. The tests cannot
    # see it: their fixtures use ids like 42. This is the same trap `_on_select_gesture`
    # documents for a float in an int slot.
    generated = pyqtSignal("qint64", object)
    # (note_id, message, requested field names) — the regeneration could not run at all.
    # The names travel with it so a failure clears only the fields THIS request asked for.
    generate_failed = pyqtSignal("qint64", str, object)
    # (phrase, Correction, ticket) — a completed phrase check, on the Qt main thread.
    #
    # The ticket is the CALLER's, carried through untouched. The panel starts requests of its
    # own (the register toggle), so it is the only thing that knows which answer it is waiting
    # for; a ticket the app looked up when the answer arrived would always be the latest one and
    # the comparison could never fail.
    checked = pyqtSignal(str, object, int)
    # (phrase, message, ticket) — the check could not run. The message is shown as-is.
    check_failed = pyqtSignal(str, str, int)
    # (phrase, summary, ticket) — a correction was kept as a note, on the Qt main thread.
    saved = pyqtSignal(str, str, int)
    # (phrase, message, ticket) — it could not be. The note was NOT written.
    save_failed = pyqtSignal(str, str, int)
    # (text, Translation, ticket) — a completed translation, on the Qt main thread. The ticket is
    # the caller's, as for ``checked``: the panel's language picker starts requests of its own.
    translated = pyqtSignal(str, object, int)
    # (text, message, ticket) — it could not be translated. The message is shown as-is.
    translate_failed = pyqtSignal(str, str, int)
    # (ClipperFeatures) — which buttons omnia says to show, on the Qt main thread.
    features_ready = pyqtSignal(object)

    def __init__(
        self,
        client: LookupClient,
        generator: Optional[GenerateClient] = None,
        checker: Optional[CheckClient] = None,
        features: Optional[FeaturesClient] = None,
        translator: Optional[TranslateClient] = None,
    ) -> None:
        """Wrap ``client`` (and the write clients, when available) in threads.

        Args:
            client: The read-only lookup/media client.
            generator: The mutating ``/generate`` client. ``None`` disables regeneration.
            checker: The ``/check`` client. ``None`` disables phrase checking.
            features: The ``/features`` client. ``None``: the default buttons, always.
            translator: The ``/translate`` client. ``None`` disables translation.
        """
        super().__init__()
        self._client = client
        self._generator = generator
        self._checker = checker
        self._features = features
        self._translator = translator
        self._lookups = GenerationGuard()
        self._regenerations = GenerationGuard()
        self._checks = GenerationGuard()
        self._translations = GenerationGuard()
        # Only the latest features answer is wanted: an earlier one that timed out lands late,
        # and fails open (every button), which would undo what omnia just said.
        self._feature_asks = GenerationGuard()

    def _next_generation(self) -> int:
        """Start a new LOOKUP, superseding the previous one AND any regeneration in flight.

        A regeneration is only wanted while its note is the one the user is looking at, and a
        new lookup is precisely the moment they stop looking at it. The same goes for a check
        or a translation: it is an answer about the text that WAS selected, and left to land over a new selection
        it is not stale decoration but a wrong answer to the question on screen. ``probe``
        deliberately does NOT come through here — see its docstring.
        """
        self._regenerations.invalidate()
        self._checks.invalidate()
        self._translations.invalidate()
        return self._lookups.invalidate()

    def _is_current(self, generation: int) -> bool:
        return self._lookups.is_current(generation)

    def probe(self, word: str) -> None:
        """Ask (in the background) how many notes match ``word``; emits :attr:`probed`.

        Supersedes the previous PROBE only. A probe is the cheap existence check behind the
        "+" pill and it changes nothing the panel shows, so it must not invalidate a
        regeneration: selecting any other word while a field is generating would otherwise
        drop the answer on arrival, leaving the row disabled and the spinner ticking forever
        over a note Anki had already rewritten and been paid for.
        """
        word = word.strip()
        if not word:
            return
        generation = self._lookups.invalidate()

        def work() -> None:
            try:
                view = self._client.lookup(word)
                count = len(view.cards)
            except LookupUnavailableError:
                count = -1  # unknown: leave the overlay's neutral appearance
            except Exception:
                count = -1
            if self._is_current(generation):
                self.probed.emit(word, count)

        self._spawn(work)

    def lookup(self, word: str) -> None:
        """Run a full lookup for ``word``; emits :attr:`finished` or :attr:`failed`."""
        word = word.strip()
        if not word:
            return
        generation = self._next_generation()

        def work() -> None:
            try:
                view: Optional[LookupView] = self._client.lookup(word)
            except LookupUnavailableError as exc:
                if self._is_current(generation):
                    self.failed.emit(word, str(exc))
                return
            except Exception:
                if self._is_current(generation):
                    self.failed.emit(word, "The lookup failed unexpectedly.")
                return
            if self._is_current(generation) and view is not None:
                self.finished.emit(word, view)

        self._spawn(work)

    def generate(self, note_id: int, fields: Optional[Sequence[str]] = None) -> None:
        """Regenerate ``fields`` of ``note_id`` (``None`` = the whole note), in the background.

        Emits :attr:`generated` with the per-field outcome, or :attr:`generate_failed` when the
        request could not run. Both carry the note id so the panel applies the answer to the
        note it was asked for, even if the user has stepped to another one meanwhile.

        Unlike a lookup this does NOT supersede its predecessors: two fields regenerating at
        once are both still wanted. Only a new lookup invalidates them.
        """
        if self._generator is None:
            self.generate_failed.emit(
                note_id,
                "Regenerating from the clipper is not available in this build.",
                tuple(fields or ()),
            )
            return
        generation = self._regenerations.current()
        requested = None if fields is None else list(fields)
        generator = self._generator

        def work() -> None:
            try:
                outcome = generator.generate(note_id, requested)
            except GenerateError as exc:
                if self._regenerations.is_current(generation):
                    self.generate_failed.emit(note_id, str(exc), tuple(requested or ()))
                return
            except Exception:
                if self._regenerations.is_current(generation):
                    self.generate_failed.emit(
                        note_id,
                        "The regeneration failed unexpectedly.",
                        tuple(requested or ()),
                    )
                return
            if self._regenerations.is_current(generation):
                self.generated.emit(note_id, outcome)

        self._spawn(work, name="omnia-generate")

    def save(self, text: str, mode: str = "", ticket: int = 0) -> None:
        """Keep a correction as a note, in the background; emits :attr:`saved` or
        :attr:`save_failed`.

        Unlike a check this does NOT supersede its predecessors, and must not: a save is a
        finished act, not a view of something. Two saves in flight are two notes the user asked
        for, and dropping the first because the second started would silently lose one.

        It is not cancelled by a new selection either, for the same reason — :meth:`cancel_check`
        deliberately leaves it alone. The ticket still travels so the PANEL can decide whether to
        say anything; the note is written regardless.
        """
        phrase = (text or "").strip()
        if not phrase:
            return
        if self._checker is None:
            self.save_failed.emit(
                phrase, "Saving a correction is not available in this build.", ticket
            )
            return
        checker = self._checker

        def work() -> None:
            try:
                result = checker.save(phrase, mode)
            except CheckError as exc:
                self.save_failed.emit(phrase, str(exc), ticket)
                return
            except Exception:
                self.save_failed.emit(phrase, "The save failed unexpectedly.", ticket)
                return
            self.saved.emit(phrase, result.summary, ticket)

        self._spawn(work, name="omnia-save")

    def cancel_check(self) -> None:
        """Abandon a check in flight, without starting one.

        Called when the panel it would have drawn into is dismissed. Without it the answer is
        still "current" when it lands, and :meth:`CorrectionPanel._present` shows, raises and
        ACTIVATES the panel unconditionally — so a correction for a phrase the user left behind
        pops back onto the screen and takes keyboard focus from whatever they are now typing in.

        A probe deliberately does not do this (see :meth:`probe`), and it is the only thing a new
        selection fires, which is why the dismissal has to say so itself.
        """
        self._checks.invalidate()

    def check(
        self, text: str, mode: str = "", refresh: bool = False, ticket: int = 0
    ) -> None:
        """Correct ``text`` in the background; emits :attr:`checked` or :attr:`check_failed`.

        Unlike a regeneration this DOES supersede its predecessors. The register toggle re-asks
        for the same phrase, so two answers for one selection can be in flight at once, and the
        slow first one may land long after the user switched — silently reverting the panel and
        flipping the toggle back under them. Only the latest is ever wanted.

        Args:
            text: The selected phrase.
            mode: ``"written"``, ``"spoken"``, or empty for whatever omnia is set to.
            refresh: True to ignore omnia's remembered answer and ask again.
            ticket: The caller's own token, echoed back with the answer. Opaque here.
        """
        phrase = (text or "").strip()
        if not phrase:
            return
        if self._checker is None:
            self.check_failed.emit(
                phrase, "Checking a phrase is not available in this build.", ticket
            )
            return
        checker = self._checker
        self._ask_latest(
            lambda: checker.check(phrase, mode, refresh),
            guard=self._checks,
            refusal=CheckError,
            unexpected="The check failed unexpectedly.",
            on_answer=lambda answer: self.checked.emit(phrase, answer, ticket),
            on_failure=lambda why: self.check_failed.emit(phrase, why, ticket),
            name="omnia-check",
        )

    def cancel_translation(self) -> None:
        """Abandon a translation in flight, for the reason :meth:`cancel_check` abandons a check."""
        self._translations.invalidate()

    def translate(
        self, text: str, target: str, refresh: bool = False, ticket: int = 0
    ) -> None:
        """Translate ``text`` in the background; emits :attr:`translated` or
        :attr:`translate_failed`.

        Supersedes its predecessors, like :meth:`check`: picking another language re-asks for the
        same text, and only the latest answer is wanted.

        Args:
            text: The selected text.
            target: The language to translate into, by its English name.
            refresh: True to ignore omnia's remembered answer and ask again.
            ticket: The caller's own token, echoed back with the answer. Opaque here.
        """
        phrase = (text or "").strip()
        if not phrase:
            return
        if self._translator is None:
            self.translate_failed.emit(
                phrase, "Translating is not available in this build.", ticket
            )
            return
        translator = self._translator
        self._ask_latest(
            lambda: translator.translate(phrase, target, refresh),
            guard=self._translations,
            refusal=TranslateError,
            unexpected="The translation failed unexpectedly.",
            on_answer=lambda answer: self.translated.emit(phrase, answer, ticket),
            on_failure=lambda why: self.translate_failed.emit(phrase, why, ticket),
            name="omnia-translate",
        )

    def _ask_latest(
        self,
        ask: Callable[[], object],
        *,
        guard: GenerationGuard,
        refusal: type[Exception],
        unexpected: str,
        on_answer: Callable[[object], None],
        on_failure: Callable[[str], None],
        name: str,
    ) -> None:
        """Run ``ask`` on a worker thread and report it, unless a newer request superseded it.

        Args:
            ask: The blocking request.
            guard: Says which request of this kind is the latest; this one becomes it.
            refusal: The client's own error, whose message is shown as-is.
            unexpected: The message for any other error (its details stay out of the panel).
            on_answer: Emits the answer.
            on_failure: Emits the message.
            name: The worker thread's name.
        """
        generation = guard.invalidate()

        def work() -> None:
            try:
                answer = ask()
            except Exception as exc:
                if guard.is_current(generation):
                    on_failure(str(exc) if isinstance(exc, refusal) else unexpected)
                return
            if guard.is_current(generation):
                on_answer(answer)

        self._spawn(work, name=name)

    def refresh_features(self) -> None:
        """Ask omnia which buttons to show, in the background; emits :attr:`features_ready`.

        Only the latest ask is answered: an earlier one may land after it (a timeout is slow,
        and fails open). A failure is an answer too: the default buttons.
        """
        client = self._features
        if client is None:
            self.features_ready.emit(ClipperFeatures())
            return
        generation = self._feature_asks.invalidate()

        def work() -> None:
            features = client.fetch()
            if self._feature_asks.is_current(generation):
                self.features_ready.emit(features)

        self._spawn(work, name="omnia-features")

    def media(self, filename: str) -> bytes | None:
        """Return a collection-media file's bytes from omnia, or ``None``.

        Synchronous on purpose: the only caller already runs on its own worker thread, because
        the bytes become a QPixmap and that is main-thread-only. Wrapping it in another thread
        would buy nothing and cost a second hop back.
        """
        return self._client.media(filename)

    @staticmethod
    def _spawn(work, name: str = "omnia-lookup") -> None:
        threading.Thread(target=work, name=name, daemon=True).start()
