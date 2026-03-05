"""ArcticFox - TUI interface using Textual."""
from textual.app import App, ComposeResult
from textual.containers import Container, ScrollableContainer
from textual.widgets import Header, Footer, Input, Static

from arctic_fox.agent import create_agent, run_agent
from arctic_fox.config import get_provider_config


class ArcticFoxTUI(App):
    """ArcticFox TUI Application."""

    CSS = """
    Screen {
        background: $surface;
    }

    #main {
        height: 100%;
        layout: vertical;
    }

    #chat-area {
        height: 1fr;
        border: solid $primary;
        margin: 1;
        background: $panel;
    }

    #input-area {
        height: auto;
        dock: bottom;
        background: $surface;
        padding: 1;
        border-top: $primary;
    }

    #message-input {
        width: 100%;
    }

    #message-input:focus {
        border: solid $accent;
    }

    #messages {
        color: $text;
        padding: 1;
    }
    """

    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+l", "clear_chat", "Clear Chat"),
        ("ctrl+n", "new_chat", "New Chat"),
    ]

    def __init__(self):
        super().__init__()
        self.agent = None
        self.conversation_history = []
        self.is_processing = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Container(id="main"):
            with ScrollableContainer(id="chat-area"):
                yield Static("Welcome to ArcticFox!\n", id="messages")
            with Container(id="input-area"):
                yield Input(placeholder="Type your message...", id="message-input")
        yield Footer()

    def on_mount(self):
        """Initialize the agent on mount."""
        self.title = "🦊 ArcticFox"
        self.sub_title = "AI Assistant"

        # Initialize agent
        try:
            self.agent = create_agent()
            config = get_provider_config()
            provider = config.get("provider", "openai").capitalize()
            model = config.get("model", "unknown")
            self.add_message(f"ArcticFox initialized with {provider} ({model})")
            self.add_message("How can I help you today?")
            self.query_one("#message-input", Input).focus()
        except Exception as e:
            import traceback
            error_msg = f"Error initializing agent: {str(e)}"
            self.add_message(error_msg)
            self.add_message("Run 'afox setup' to configure your API key.")
            traceback.print_exc()

    def add_message(self, content: str):
        """Add a message to the chat."""
        messages = self.query_one("#messages", Static)
        current = messages.content or ""
        new_content = current + "● " + content + "\n"
        messages.update(new_content)

    def on_input_submit(self, event: Input.Submit):
        """Handle input submission."""
        if self.is_processing:
            return

        user_input = event.value.strip()
        if not user_input:
            return

        # Clear input
        event.input.value = ""

        # Add user message
        self.add_message(f"You: {user_input}")
        self.conversation_history.append(("user", user_input))

        # Process with agent
        self.is_processing = True
        self.run_worker(self._process_message(user_input))

    async def _process_message(self, message: str):
        """Process message with agent in background."""
        try:
            # Build conversation context
            context = "\n".join([f"{role}: {content}" for role, content in self.conversation_history[-5:]])
            full_message = f"Conversation history:\n{context}\n\nCurrent request: {message}"

            response = run_agent(self.agent, full_message)

            self.add_message(f"Assistant: {response}")
            self.conversation_history.append(("assistant", response))
        except Exception as e:
            self.add_message(f"Error: {str(e)}")
        finally:
            self.is_processing = False

    def action_clear_chat(self):
        """Clear the chat."""
        messages = self.query_one("#messages", Static)
        messages.update("")
        self.conversation_history = []

    def action_new_chat(self):
        """Start a new chat."""
        self.action_clear_chat()
        self.add_message("New chat started. How can I help?")


def run_tui():
    """Run the TUI application."""
    app = ArcticFoxTUI()
    app.run()
