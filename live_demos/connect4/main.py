"""Entry point for the Connect 4 desktop application."""

import tkinter as tk

from ui import Connect4App


def main() -> None:
    root = tk.Tk()
    Connect4App(root)
    root.mainloop()


if __name__ == "__main__":
    main()