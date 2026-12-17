"""Pure prompt-construction helpers extracted from ``pipeline.py`` (ARC-011).

These functions take a ``GameSave`` (+ ids) and return a string. They perform
no I/O, mutate no state, and touch no module-level singletons — so they are
safe to unit-test in isolation (see ``tests/unit/test_pipeline_helpers.py``)
and to reason about independently of the ``BeatPipeline`` coordinator that
calls them.

Extracted from ``pipeline.py`` to chip at its 1042-LOC monolith. The split is
deliberately narrow: ``BeatPipeline.advance`` and the prefetch lifecycle stay
in ``pipeline.py`` because their control flow is intrinsic to the pipeline
coordinator (the audit explicitly endorses this boundary).
"""

from __future__ import annotations

from storygen.core.models import StoryNode
from storygen.core.models import one_sentence as _one_sentence
from storygen.storage.save import GameSave
from storygen.storage.tree import path_from_root, segment_since_last_summary

__all__ = [
    "build_beat_prompt",
    "pacing_hint_for_depth",
    "resolve_chosen_text",
]


def build_beat_prompt(save: GameSave, from_node_id: str, choice_text: str) -> str:
    """Compose the user-side prompt sent to the beat agent.

    Includes:
      - Cast roster (names + brief descriptions) so the model doesn't drift
        on character traits or invent new ones.
      - The last major beat's accumulated summary (if any).
      - Full narration of all beats since that major beat, in order.
      - The choice the player just made.
    """
    sections: list[str] = []

    # Cast - one-liner for quick ID plus full backstory so the beat agent
    # can naturally reference character history and relationships.
    if save.characters:
        cast_lines: list[str] = []
        for c in save.characters:
            # backstory_summary is auto-derived as the first sentence of
            # backstory, so only fold it into the one-liner when there is no
            # full backstory line following — otherwise the same sentence
            # would be sent twice per character per beat.
            role = " [PLAYER-CONTROLLED PROTAGONIST]" if c.id == save.player_character_id else ""
            line = (
                f"- [{c.id}] {c.name}{role}: {_one_sentence(c.personality)}"
                + (
                    f" {_one_sentence(c.backstory_summary)}"
                    if c.backstory_summary and not c.backstory
                    else ""
                )
                + f" ({_one_sentence(c.physical_description)})"
            )
            if c.backstory:
                line += f"\n  Backstory: {c.backstory}"
            cast_lines.append(line)
        sections.append("CAST:\n" + "\n".join(cast_lines))

    if save.story_outline is not None:
        outline = save.story_outline
        outline_lines = [f"Overall direction: {outline.summary}"]
        if outline.major_events:
            outline_lines.append("Possible milestones (not mandatory):\n" + "\n".join(f"- {item}" for item in outline.major_events))
        if outline.possible_directions:
            outline_lines.append("Possible branches (follow player choices):\n" + "\n".join(f"- {item}" for item in outline.possible_directions))
        if outline.open_threads:
            outline_lines.append("Open threads (develop only when natural):\n" + "\n".join(f"- {item}" for item in outline.open_threads))
        sections.append("FLEXIBLE STORY OUTLINE:\n" + "\n".join(outline_lines) + "\nThis outline is guidance, not a script. Player choices and established events take priority.")

    memory_lines: list[str] = []
    for character in save.characters:
        if character.id == save.player_character_id:
            continue
        if character.memories:
            memory_lines.append(f"- [{character.id}] {character.name}:")
            for memory in character.memories:
                memory_lines.append(
                    f"  - ({memory.kind}, importance {memory.importance}/3) {memory.text}"
                )
    if memory_lines:
        sections.append(
            "NPC MEMORIES (personal recollections; impressions may be subjective):\n"
            + "\n".join(memory_lines)
            + "\nDo not assume a character knows events they did not witness or learn about."
        )

    if save.relationships:
        char_names = {c.id: c.name for c in save.characters}
        name_to_id = {c.name: c.id for c in save.characters}

        def _resolve(key: str) -> str:
            if key in char_names:
                return char_names[key]
            return key  # already a name or unknown

        known = set(char_names) | set(name_to_id)
        rel_lines = [
            f"- {_resolve(r.char_a_id)} ↔ {_resolve(r.char_b_id)}:"
            f" {r.type.value} (strength {r.strength}) — {r.context}"
            for r in save.relationships
            if r.char_a_id in known and r.char_b_id in known
        ]
        if rel_lines:
            sections.append("RELATIONSHIPS:\n" + "\n".join(rel_lines))

    prev_summary, segment = segment_since_last_summary(save, from_node_id)
    if prev_summary:
        sections.append(f"STORY-SO-FAR SUMMARY:\n{prev_summary}")

    if segment:
        beat_lines: list[str] = []
        for node in segment:
            chosen = resolve_chosen_text(save, node)
            # The root node holds the back-cover marketing blurb, not story
            # narration — label it so the beat agent doesn't mistake it for
            # an in-story event.
            if node.parent_id is None:
                line = (
                    f"- [Opening blurb — marketing copy, not in-story narration] {node.narration}"
                )
            else:
                line = f"- {node.narration}"
            if chosen:
                line += f"\n  -> player chose: {chosen}"
            beat_lines.append(line)
        sections.append("BEATS SINCE LAST SUMMARY:\n" + "\n".join(beat_lines))

    sections.append(f"PLAYER JUST CHOSE: {choice_text}")

    # Pacing is measured in MAJOR beats so far (the unit target_major_beats
    # is denominated in), not total beats. Count across the full ancestor
    # path, excluding the root (its is_major=True marks the marketing blurb,
    # not a real beat). total_beats is the raw beat count (also root-excluded)
    # used as a runaway guard in case the model under-marks is_major.
    full_chain = path_from_root(save, from_node_id)
    major_so_far = sum(1 for n in full_chain if n.is_major and n.parent_id is not None)
    total_beats = max(len(full_chain) - 1, 0)
    pacing_hint = pacing_hint_for_depth(
        major_so_far, save.target_major_beats, save.pacing, total_beats=total_beats
    )
    if pacing_hint:
        sections.append(pacing_hint.strip())
    return "\n\n".join(sections)


def _pacing_multiplier(pacing: str) -> float:
    return {"slow": 1.4, "fast": 0.7}.get(pacing, 1.0)


def pacing_hint_for_depth(
    depth: int, target: int, pacing: str = "moderate", *, total_beats: int = 0
) -> str:
    """Offer pacing guidance without imposing a story-length limit.

    target is an approximate narrative pacing target, not a deadline.
    The player may continue exploring, pursue new goals, or let the story
    end naturally whenever its actual events call for it. total_beats
    remains accepted for compatibility but never forces an ending.
    """
    del total_beats
    multiplier = _pacing_multiplier(pacing)
    silent_threshold = max(int(target * 0.3 * multiplier), 1)
    tension_threshold = max(int(target * 0.6 * multiplier), 1)
    climax_threshold = max(int(target * 0.9 * multiplier), 1)

    if depth <= silent_threshold:
        tier = 0
    elif depth <= tension_threshold:
        tier = 1
    elif depth <= climax_threshold:
        tier = 2
    else:
        tier = 3

    if tier == 0:
        return ""
    if tier == 1:
        return f" Progress: {depth} of ~{target} major beats so far. Keep tension rising at a natural pace."
    if tier == 2:
        return (
            f" Progress: {depth} of ~{target} major beats so far. The central conflict"
            " may be approaching an important turning point, but do not rush it."
            " Let the player's choices and established events determine what happens."
        )
    return (
        f" Progress: the approximate target of ~{target} major beats has been reached"
        f" ({depth} major beats so far). This is guidance, NOT a length limit or"
        " an instruction to end. If the central conflict is resolved, the story"
        " may continue with its consequences, a changed objective, new places,"
        " relationships, or further adventures when those follow naturally."
        " Only set is_ending=true when the story genuinely reaches a satisfying"
        " stopping point; otherwise provide meaningful choices to continue."
    )


def resolve_chosen_text(save: GameSave, node: StoryNode) -> str:
    """Look up the player-facing text of the choice that led to ``node``."""
    if node.chosen_choice_id is None or node.parent_id is None:
        return ""
    parent = save.nodes.get(node.parent_id)
    if parent is None:
        return ""
    for c in parent.choices:
        if c.id == node.chosen_choice_id:
            return c.text
    return ""
