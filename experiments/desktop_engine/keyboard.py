from tools.built_in.live_portal import Portal


class KeyboardPortal(Portal):

    def start(self):
        d = self.d

        self.session = self.request(
            self.remote.CreateSession,
            session_handle_token=self.new_token()
        )["session_handle"]

        self.request(
            self.remote.SelectDevices,
            self.session,
            types=d.UInt32(1)
        )

        result = self.request(
            self.remote.Start,
            self.session,
            ""
        )

        if not int(result.get("devices", 0)) & 1:
            raise PermissionError(
                "Keyboard access was not granted"
            )

    @staticmethod
    def new_token():
        import uuid
        return "noodle_" + uuid.uuid4().hex

    def key(self, keysym, pressed):
        if self.session is None:
            raise RuntimeError("No active session")

        self.remote.NotifyKeyboardKeysym(
            self.session,
            self.options(),
            self.d.Int32(keysym),
            self.d.UInt32(int(pressed)),
            timeout=5
        )

    def tap(self, keysym):
        try:
            self.key(keysym, True)
        finally:
            self.key(keysym, False)

    def shortcut(self, *keys):
        if not 1 <= len(keys) <= 4:
            raise ValueError("Invalid shortcut")

        pressed = []

        try:
            for key in keys:
                pressed.append(key)
                self.key(key, True)
        finally:
            for key in reversed(pressed):
                try:
                    self.key(key, False)
                except Exception:
                    pass

    def type_text(self, text):
        if not isinstance(text, str) or len(text) > 500:
            raise ValueError("Invalid text")

        if any(not 32 <= ord(c) <= 126 for c in text):
            raise ValueError("Initial test supports ASCII only")

        for char in text:
            self.tap(ord(char))
