import unittest

from core.permissions import (
    instructional,
    search_destination,
    allowed_tools,
)


class PermissionTests(unittest.TestCase):

    def test_instructional_requests(self):
        for prompt in (
            "How do I open Firefox?",
            "Show me how to open Firefox",
            "Explain how to change volume",
            "Can you tell me how to open Spotify",
        ):
            self.assertTrue(instructional(prompt))

    def test_action_requests(self):
        self.assertFalse(instructional("Open Firefox"))
        self.assertFalse(instructional("Play Tame Impala"))

    def test_music_search(self):
        self.assertEqual(
            search_destination("Play Tame Impala"),
            "https://open.spotify.com/search/Tame%20Impala"
        )

    def test_web_search(self):
        self.assertEqual(
            search_destination("Look up Minecraft"),
            "https://www.google.com/search?q=Minecraft"
        )

    def test_instructional_tool_restriction(self):
        self.assertEqual(
            allowed_tools(
                "How do I open Firefox?",
                {"desktop_open_app", "desktop_open_url", "web_search"}
            ),
            {"web_search"}
        )

    def test_no_instructional_search(self):
        self.assertIsNone(
            search_destination("How do I play Tame Impala?")
        )
