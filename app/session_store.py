from collections import defaultdict


class SessionStore:
    def __init__(self, max_turns: int = 10):
        self.max_turns = max_turns
        self._sessions = defaultdict(list)

    def _key(self, user_id: str, session_id: str) -> str:
        return f"{user_id}::{session_id}"

    def get_history(self, user_id: str, session_id: str) -> list[dict]:
        return list(self._sessions[self._key(user_id, session_id)])

    def append_turn(self, user_id: str, session_id: str, question: str, answer: str) -> None:
        key = self._key(user_id, session_id)
        self._sessions[key].append({"question": question, "answer": answer})
        if len(self._sessions[key]) > self.max_turns:
            self._sessions[key] = self._sessions[key][-self.max_turns :]
