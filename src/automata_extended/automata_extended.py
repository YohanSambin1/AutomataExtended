from automata.fa.dfa import DFA
from PIL import Image


class DFAPlus(DFA):
    """DFA d'automata-lib avec quelques méthodes en plus."""

    def export_image(self, path: str) -> Image.Image:
        """Écrit le diagramme de l'automate dans ``path``.png et renvoie l'image."""
        self.show_diagram().draw(f"{path}.png", prog="dot")
        return Image.open(f"{path}.png")

    def minimize(self):
        # TODO : algorithme de minimisation
        pass

    def print_pair_table(self):
        # TODO : table des paires distinguables
        pass
