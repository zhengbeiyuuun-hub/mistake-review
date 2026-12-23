from pathlib import Path


def main() -> None:
    """Launch the packaged Streamlit app on loopback only."""
    from streamlit.web.cli import main as streamlit

    streamlit(
        args=[
            "run",
            str(Path(__file__).with_name("app.py")),
            "--server.address=127.0.0.1",
            "--browser.serverAddress=127.0.0.1",
            "--browser.gatherUsageStats=false",
        ],
        prog_name="mistake-review",
    )
