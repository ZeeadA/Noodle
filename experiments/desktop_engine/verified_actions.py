import time


class VerifiedActions:

    def __init__(self, accessibility):
        self.accessibility = accessibility

    def count(self, snapshot, role, name=None):
        return sum(
            1 for control in snapshot["controls"]
            if control["role"] == role
            and (name is None or control["name"] == name)
        )

    def activate_and_verify(
        self,
        application,
        target_role,
        target_name,
        action,
        expected_role,
        expected_delta=1,
        timeout=3.0
    ):
        started = time.monotonic()

        result = {
            "status": "unverified",
            "accepted": False,
            "verified": False,
            "before": None,
            "after": None,
            "error": None
        }

        try:
            snapshot = self.accessibility.inspect(application)

            matches = [
                c for c in snapshot["controls"]
                if c["role"] == target_role
                and c["name"] == target_name
                and c["enabled"]
                and action in c["actions"]
            ]

            if len(matches) != 1:
                raise LookupError(
                    f"Expected one target, found {len(matches)}"
                )

            before = self.count(snapshot, expected_role)
            result["before"] = before

            execution = self.accessibility.activate(
                matches[0]["id"],
                action
            )

            result["accepted"] = execution["accepted"]

            if not result["accepted"]:
                result["status"] = "rejected"
                return result

            deadline = time.monotonic() + timeout

            while time.monotonic() < deadline:
                current = self.accessibility.inspect(application)
                after = self.count(current, expected_role)

                result["after"] = after

                if after == before + expected_delta:
                    result["verified"] = True
                    result["status"] = "success"
                    break

                time.sleep(0.1)

            return result

        except Exception as error:
            result["status"] = "error"
            result["error"] = str(error)
            return result

        finally:
            result["elapsed_ms"] = round(
                (time.monotonic() - started) * 1000,
                2
            )
