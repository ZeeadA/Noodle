"""Native media discovery and verified playback control."""

import asyncio

from dbus_next.aio import MessageBus
from dbus_next.constants import BusType


PREFIX = "org.mpris.MediaPlayer2."
PATH = "/org/mpris/MediaPlayer2"
INTERFACE = "org.mpris.MediaPlayer2.Player"


class MediaController:

    async def _connect(self):
        return await MessageBus(
            bus_type=BusType.SESSION
        ).connect()

    async def _names(self, bus):
        intro = await bus.introspect(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus"
        )

        obj = bus.get_proxy_object(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            intro
        )

        names = await obj.get_interface(
            "org.freedesktop.DBus"
        ).call_list_names()

        return sorted(
            name for name in names
            if name.startswith(PREFIX)
        )

    async def _player(self, bus, name):
        intro = await bus.introspect(name, PATH)

        obj = bus.get_proxy_object(
            name, PATH, intro
        )

        return obj.get_interface(INTERFACE)

    async def _describe(self, player, name):
        metadata = await player.get_metadata()

        def value(key, default=None):
            item = metadata.get(key)
            return item.value if item is not None else default

        return {
            "player": name,
            "status": await player.get_playback_status(),
            "title": value("xesam:title", ""),
            "artist": value("xesam:artist", []),
            "album": value("xesam:album", ""),
            "url": value("xesam:url", ""),
            "can_play": await player.get_can_play(),
            "can_pause": await player.get_can_pause(),
            "can_next": await player.get_can_go_next(),
            "can_previous": await player.get_can_go_previous(),
            "can_control": await player.get_can_control()
        }

    async def _discover(self):
        bus = await self._connect()

        try:
            players = []
            errors = []

            for name in await self._names(bus):
                try:
                    player = await self._player(bus, name)
                    players.append(
                        await self._describe(player, name)
                    )
                except Exception as exc:
                    errors.append({
                        "player": name,
                        "error": str(exc)
                    })

            return {
                "status": "success",
                "verified": False,
                "data": {
                    "players": players,
                    "errors": errors
                }
            }

        finally:
            bus.disconnect()

    async def _control(self, name, action):
        bus = await self._connect()

        try:
            if name not in await self._names(bus):
                raise ValueError("Media player unavailable")

            player = await self._player(bus, name)
            before = await self._describe(player, name)

            if not before["can_control"]:
                raise RuntimeError("Player cannot be controlled")

            operations = {
                "play": (
                    "can_play",
                    player.call_play,
                    "Playing"
                ),
                "pause": (
                    "can_pause",
                    player.call_pause,
                    "Paused"
                )
            }

            if action not in operations:
                raise ValueError("Unsupported media action")

            capability, method, expected = operations[action]

            if before["status"] == expected:
                return {
                    "status": "success",
                    "verified": True,
                    "data": {
                        "changed": False,
                        "before": before,
                        "after": before
                    }
                }

            if not before[capability]:
                raise RuntimeError(
                    f"Player does not support {action}"
                )

            await method()

            after = before

            for _ in range(30):
                after = await self._describe(player, name)

                if after["status"] == expected:
                    return {
                        "status": "success",
                        "verified": True,
                        "data": {
                            "changed": True,
                            "before": before,
                            "after": after
                        }
                    }

                await asyncio.sleep(0.1)

            return {
                "status": "unverified",
                "verified": False,
                "data": {
                    "before": before,
                    "after": after
                },
                "error": "Playback state could not be verified"
            }

        finally:
            bus.disconnect()

    def _run(self, operation):
        try:
            return asyncio.run(
                asyncio.wait_for(operation, timeout=10)
            )
        except Exception as exc:
            return {
                "status": "error",
                "verified": False,
                "data": None,
                "error": str(exc) or type(exc).__name__
            }

    def discover(self):
        return self._run(self._discover())

    def control(self, player, action):
        return self._run(
            self._control(player, action)
        )
