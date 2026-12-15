import inspect


class RequestRouter:

    def __init__(self, controller):
        self.controller = controller

        self.methods = {
            "conversation.new": controller.new_conversation,
            "conversation.list": controller.list_conversations,
            "conversation.rename": controller.rename_conversation,
            "conversation.history": controller.history,
            "conversation.activity": controller.activity,
            "task.submit": controller.send,
            "task.status": controller.task_status,
            "task.cancel": controller.cancel,
            "system.ping": self.ping
        }

    def ping(self):
        return {
            "service": "noodle",
            "protocol_version": 1,
            "status": "ready"
        }

    def error(self, request_id, code, message):
        return {
            "id": request_id,
            "ok": False,
            "error": {
                "code": code,
                "message": message
            }
        }

    def dispatch(self, request):
        if not isinstance(request, dict):
            return self.error(
                None, "invalid_request",
                "Request must be an object"
            )

        request_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if (
            not isinstance(request_id, str)
            or not request_id
            or len(request_id) > 128
        ):
            return self.error(
                None, "invalid_request",
                "Invalid request ID"
            )

        if not isinstance(method, str):
            return self.error(
                request_id, "invalid_request",
                "Invalid method"
            )

        if not isinstance(params, dict):
            return self.error(
                request_id, "invalid_params",
                "Parameters must be an object"
            )

        handler = self.methods.get(method)

        if handler is None:
            return self.error(
                request_id, "method_not_found",
                "Unknown method"
            )

        try:
            inspect.signature(handler).bind(**params)
        except TypeError:
            return self.error(
                request_id, "invalid_params",
                "Incorrect method parameters"
            )

        try:
            result = handler(**params)

            return {
                "id": request_id,
                "ok": True,
                "result": result
            }

        except PermissionError:
            return self.error(
                request_id, "forbidden",
                "Access denied"
            )

        except KeyError:
            return self.error(
                request_id, "not_found",
                "Requested resource does not exist"
            )

        except (ValueError, TypeError):
            return self.error(
                request_id, "invalid_params",
                "Invalid parameter value"
            )

        except RuntimeError:
            return self.error(
                request_id, "operation_failed",
                "Operation could not be completed"
            )

        except Exception:
            return self.error(
                request_id, "internal_error",
                "Internal service error"
            )
