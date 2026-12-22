import uvicorn


def main() -> None:
    uvicorn.run("meowmeow.agent.server:app", host="127.0.0.1", port=8000)
