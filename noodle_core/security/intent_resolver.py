"""Resolve proposed media intents into concrete action candidates.

Candidates are not execution permissions.
"""

from dataclasses import dataclass

from noodle_core.security.intent import Intent


@dataclass(frozen=True)
class ActionCandidate:
    capability: str
    target: str
    description: str


@dataclass(frozen=True)
class Resolution:
    status: str
    candidates: tuple = ()
    reason: str = ""


class IntentResolver:

    def __init__(self, media_discover):
        self.media_discover = media_discover

    def resolve(self, intent):
        if not isinstance(intent, Intent):
            return Resolution(
                "rejected", reason="Invalid intent"
            )

        if intent.kind != "action":
            return Resolution(
                "no_action",
                reason="No action requested"
            )

        if intent.operation not in {
            "media.pause",
            "media.play"
        }:
            return Resolution(
                "unsupported",
                reason="Operation not implemented by this resolver"
            )

        try:
            result = self.media_discover()

            if result.status != "success":
                return Resolution(
                    "unavailable",
                    reason="Media discovery failed"
                )

            if result.data.get("errors"):
                return Resolution(
                    "unavailable",
                    reason="Media discovery incomplete"
                )

            players = result.data.get("players", [])

            if not players:
                return Resolution(
                    "unavailable",
                    reason="No media sessions found"
                )

            if intent.target.strip():
                target = intent.target.strip().casefold()

                players = [
                    player for player in players
                    if target in {
                        player.get("player", "").casefold(),
                        player.get("title", "").casefold(),
                        *[
                            artist.casefold()
                            for artist in player.get("artist", [])
                        ]
                    }
                ]

            if not players:
                return Resolution(
                    "unavailable",
                    reason="Requested media session not found"
                )

            if len(players) != 1:
                return Resolution(
                    "ambiguous",
                    reason="Multiple media sessions match"
                )

            player = players[0]

            operation = intent.operation.split(".")[-1]
            expected = (
                "Paused" if operation == "pause"
                else "Playing"
            )

            already_satisfied = (
                player.get("status") == expected
            )

            if not (
                player.get("can_control")
                and (
                    already_satisfied
                    or player.get(f"can_{operation}")
                )
            ):
                return Resolution(
                    "unavailable",
                    reason="Player does not support this action"
                )

            name = player.get("player", "")

            if not name.startswith("org.mpris.MediaPlayer2."):
                return Resolution(
                    "rejected",
                    reason="Invalid media player identity"
                )

            return Resolution(
                "resolved",
                candidates=(
                    ActionCandidate(
                        capability=intent.operation,
                        target=name,
                        description=(
                            f"{operation.capitalize()} "
                            f"{player.get('title') or name}"
                        )
                    ),
                )
            )

        except Exception as exc:
            return Resolution(
                "error",
                reason=f"{type(exc).__name__}: {exc}"
            )
