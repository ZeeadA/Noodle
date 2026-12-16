from noodle_core.gateway.client import GatewayClient


class UnifiedMemory:

    def __init__(self, socket_path=None):
        self.client = GatewayClient(
            path=socket_path,
            timeout=3
        )

        self.active_id = None

        chats = self.chats()

        if chats:
            self.active_id = chats[0][0]
        else:
            self.active_id = self.new_chat()

    def chats(self):
        rows = self.client.call("conversation.list")

        return [
            (row["id"], row["title"])
            for row in rows
        ]

    def new_chat(self, title="New chat"):
        cid = self.client.call("conversation.new")

        if title != "New chat":
            self.rename_chat_id(cid, title)

        return cid

    def select_chat(self, cid):
        if cid not in dict(self.chats()):
            raise ValueError("Chat not found")

        self.active_id = cid

    def rename_chat_id(self, cid, title):
        title = " ".join(title.split())

        if not 1 <= len(title) <= 80:
            raise ValueError(
                "Title must contain 1 to 80 characters"
            )

        self.client.call(
            "conversation.rename",
            conversation_id=cid,
            title=title
        )

    def rename_chat(self, title):
        self.rename_chat_id(
            self.active_id,
            title
        )

    def transcript(self):
        messages = self.client.call(
            "conversation.history",
            conversation_id=self.active_id,
            limit=200
        )

        rows = []
        prompt = None

        for message in messages:
            role = message["role"]
            content = message["content"]

            if role == "user":
                prompt = content

            elif role == "assistant" and prompt is not None:
                rows.append(
                    (prompt, content, "", [])
                )
                prompt = None

        return rows

    def enabled(self):
        return True

    def has_attachments(self):
        return False

    def close(self):
        pass
