from automata_extended.automata_extended import DFAPlus


def main() -> None:
    my_dfa = DFAPlus(
        states={"q0", "q1", "q2"},
        input_symbols={"0", "1"},
        transitions={
            "q0": {"0": "q0", "1": "q1"},
            "q1": {"0": "q0", "1": "q2"},
            "q2": {"0": "q2", "1": "q1"},
        },
        initial_state="q0",
        final_states={"q1"},
    )
    my_dfa.export_image("./export").show()
