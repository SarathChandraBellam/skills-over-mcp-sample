"""Vercel entrypoint: Vercel's Python runtime serves the ASGI ``app`` defined here."""

from skills_mcp.server import create_app

app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
