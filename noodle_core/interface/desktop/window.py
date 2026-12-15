import os
import sys

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QTextBrowser,
    QTextEdit,
    QLabel,
    QSplitter,
    QInputDialog
)

from noodle_core.gateway.client import GatewayClient


STYLE = """
QWidget {
    background: #17191e;
    color: #e4e6eb;
    font-size: 14px;
}
QPushButton {
    background: #292d36;
    border: 1px solid #383d48;
    border-radius: 9px;
    padding: 10px 16px;
}
QPushButton:hover {
    background: #363c48;
}
QPushButton:disabled {
    color: #626773;
}
QListWidget {
    background: #13151a;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 13px;
    margin: 3px;
    border-radius: 7px;
}
QListWidget::item:selected {
    background: #303641;
}
QTextBrowser {
    background: #1b1e24;
    border: none;
    padding: 18px;
    selection-background-color: #465570;
}
QTextEdit {
    background: #22262e;
    border: 1px solid #393f4b;
    border-radius: 12px;
    padding: 12px;
}
QSplitter::handle {
    background: #292d36;
    width: 1px;
}
QLabel#heading {
    font-size: 25px;
    font-weight: 600;
}
QLabel#status {
    color: #8c96a8;
    font-size: 12px;
}
QPushButton#send {
    background: #dce5f4;
    color: #151922;
    font-weight: 600;
}
"""


class NoodleWindow(QMainWindow):

    def __init__(self, client):
        super().__init__()

        self.client = client
        self.conversation_id = None
        self.active_tasks = {}
        self.last_render = None

        self.setWindowTitle("Noodle")
        self.resize(1150, 800)
        self.setMinimumSize(720, 500)

        root = QWidget()
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        sidebar = QWidget()
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 18, 14, 18)

        logo = QLabel("Noodle")
        logo.setObjectName("heading")
        side.addWidget(logo)

        self.new_button = QPushButton("+ New chat")
        self.new_button.clicked.connect(self.new_chat)
        side.addWidget(self.new_button)

        side.addWidget(QLabel("Conversations"))

        self.conversations = QListWidget()
        self.conversations.currentItemChanged.connect(
            self.select_chat
        )
        side.addWidget(self.conversations, 1)

        self.rename_button = QPushButton("Rename conversation")
        self.rename_button.clicked.connect(self.rename_chat)
        side.addWidget(self.rename_button)

        self.connection_status = QLabel("Connecting...")
        self.connection_status.setObjectName("status")
        side.addWidget(self.connection_status)

        main = QWidget()
        content = QVBoxLayout(main)
        content.setContentsMargins(24, 18, 24, 18)

        self.heading = QLabel("New chat")
        self.heading.setObjectName("heading")
        content.addWidget(self.heading)

        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(False)
        content.addWidget(self.chat, 1)

        self.activity_button = QPushButton("Live activity")
        self.activity_button.setCheckable(True)
        self.activity_button.toggled.connect(
            self.toggle_activity
        )
        content.addWidget(self.activity_button)

        self.activity_panel = QTextBrowser()
        self.activity_panel.setMaximumHeight(200)
        self.activity_panel.hide()
        content.addWidget(self.activity_panel)

        self.prompt = QTextEdit()
        self.prompt.setPlaceholderText("Ask Noodle anything...")
        self.prompt.setFixedHeight(110)
        content.addWidget(self.prompt)

        controls = QHBoxLayout()

        self.status = QLabel("Ready")
        self.status.setObjectName("status")
        controls.addWidget(self.status, 1)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_task)
        controls.addWidget(self.stop_button)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("send")
        self.send_button.clicked.connect(self.send)
        controls.addWidget(self.send_button)

        content.addLayout(controls)

        splitter.addWidget(sidebar)
        splitter.addWidget(main)
        splitter.setSizes([250, 900])
        splitter.setStretchFactor(1, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)

        self.load_conversations()

        if self.conversations.count() == 0:
            self.new_chat()

        self.timer.start(350)

    def toggle_activity(self, visible):
        self.activity_panel.setVisible(visible)

    def load_conversations(self):
        chats = self.client.call("conversation.list")
        selected = self.conversation_id

        self.conversations.blockSignals(True)
        self.conversations.clear()

        selected_item = None

        for chat in chats:
            item = QListWidgetItem(chat["title"])
            item.setData(
                Qt.ItemDataRole.UserRole,
                chat["id"]
            )
            self.conversations.addItem(item)

            if chat["id"] == selected:
                selected_item = item

        if selected_item is None and self.conversations.count():
            selected_item = self.conversations.item(0)

        if selected_item is not None:
            self.conversations.setCurrentItem(selected_item)

        self.conversations.blockSignals(False)

        if selected_item is not None:
            self.select_chat(selected_item)

    def new_chat(self):
        try:
            self.conversation_id = self.client.call(
                "conversation.new"
            )
            self.load_conversations()
        except Exception as exc:
            self.status.setText(str(exc))

    def select_chat(self, item, previous=None):
        if item is None:
            return

        self.conversation_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        self.heading.setText(item.text())
        self.last_render = None
        self.refresh()

    def rename_chat(self):
        if not self.conversation_id:
            return

        title, accepted = QInputDialog.getText(
            self,
            "Rename conversation",
            "Title:",
            text=self.heading.text()
        )

        if accepted:
            try:
                self.client.call(
                    "conversation.rename",
                    conversation_id=self.conversation_id,
                    title=title
                )
                self.load_conversations()
            except Exception as exc:
                self.status.setText(str(exc))

    def send(self):
        sid = self.conversation_id
        prompt = self.prompt.toPlainText().strip()

        if not sid or not prompt or sid in self.active_tasks:
            return

        try:
            tid = self.client.call(
                "task.submit",
                conversation_id=sid,
                prompt=prompt
            )

            self.active_tasks[sid] = {
                "id": tid,
                "prompt": prompt
            }

            self.prompt.clear()
            self.refresh()

        except Exception as exc:
            self.status.setText(str(exc))

    def stop_task(self):
        sid = self.conversation_id
        task = self.active_tasks.get(sid)

        if task:
            try:
                self.client.call(
                    "task.cancel",
                    conversation_id=sid,
                    task_id=task["id"]
                )
                self.status.setText("Stopping...")
            except Exception as exc:
                self.status.setText(str(exc))

    def refresh(self):
        sid = self.conversation_id

        if not sid:
            return

        try:
            activity = self.client.call(
                "conversation.activity",
                conversation_id=sid
            )

            history = self.client.call(
                "conversation.history",
                conversation_id=sid
            )

            pending = self.active_tasks.get(sid)
            task = None
            finished = False

            if pending:
                task = activity["tasks"].get(pending["id"])

                result = self.client.call(
                    "task.status",
                    conversation_id=sid,
                    task_id=pending["id"]
                )

                finished = result["status"] in (
                    "completed", "cancelled", "error", "failed"
                )

                if finished:
                    history = self.client.call(
                        "conversation.history",
                        conversation_id=sid
                    )

                    self.active_tasks.pop(sid, None)

            lines = []

            for message in history:
                name = (
                    "You"
                    if message["role"] == "user"
                    else "Noodle"
                )

                lines.append(
                    f"{name}\n\n{message['content']}"
                )

            if pending and not finished:
                lines.append(
                    "You\n\n" + pending["prompt"]
                )

                if task and task["response"]:
                    lines.append(
                        "Noodle\n\n" + task["response"]
                    )

            if not lines:
                lines.append(
                    "How can I help you today?"
                )

            rendered = "\n\n" + "\n\n".join(lines)

            if rendered != self.last_render:
                scrollbar = self.chat.verticalScrollBar()

                near_bottom = (
                    scrollbar.maximum() - scrollbar.value()
                    < 60
                )

                self.chat.setPlainText(rendered)

                if near_bottom or self.last_render is None:
                    scrollbar.setValue(scrollbar.maximum())

                self.last_render = rendered

            if task is None and activity["tasks"]:
                task = list(activity["tasks"].values())[-1]

            details = []

            if task:
                if task["thinking"]:
                    details.append(task["thinking"])

                for tool in task["tools"].values():
                    details.append(
                        f"Tool: {tool.get('capability', 'Unknown')}"
                        f" — {tool.get('status', 'unknown')}"
                    )

                for agent in task["specialists"].values():
                    details.append(
                        f"Specialist: {agent.get('goal', agent.get('subagent_id', 'Agent'))}"
                        f" — {agent.get('status', 'unknown')}"
                    )

            self.activity_panel.setPlainText(
                "\n\n".join(details)
                or "No activity yet."
            )

            busy = sid in self.active_tasks

            self.send_button.setEnabled(not busy)
            self.stop_button.setEnabled(busy)

            self.status.setText(
                task["status"].capitalize()
                if task else "Ready"
            )

            self.connection_status.setText(
                "Core connected · Local AI"
            )

            if finished:
                QTimer.singleShot(
                    0,
                    self.load_conversations
                )

        except Exception as exc:
            self.connection_status.setText(
                "Core connection unavailable"
            )
            self.status.setText(str(exc))


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)

    path = (
        Path(os.environ["XDG_RUNTIME_DIR"])
        / "noodle-test"
        / "gateway.sock"
    )

    client = GatewayClient(path, timeout=2)

    window = NoodleWindow(client)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
