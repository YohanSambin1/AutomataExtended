# automata-extended

Extension pédagogique de **automata-lib 9.2.0** : algorithmes sur les
automates finis, expressions régulières (dérivées de Brzozowski), grammaires, arbres de dérivation,
monoïde syntaxique, visualisation (DOT, SVG, TikZ, animation HTML) et génération d'exercices.

* La bibliothèque d'origine n'est **jamais modifiée** : tout est ajouté par héritage + mixins.
* Les 62 objectifs du §4.1 du sujet sont implémentés — voir [`REQUIREMENTS.md`](REQUIREMENTS.md)
  (objectif → méthode → complexité, tableau généré depuis les docstrings et vérifié par un test).
* Tous les automates restent **immuables** : une méthode ne modifie jamais `self`, elle renvoie un
  nouvel automate, ce qui permet de chaîner : `dfa.reverse().determinize().minimize().to_regex()`.

## Installation

```bash
pip install -e .            # depuis la racine du projet
pip install -e ".[dev]"     # + pytest
```

Option : `pip install panda3d` pour la vue 3D (voir plus bas).

Il faut aussi le programme **Graphviz** (`dot`) pour les rendus `svg()`, `png()`, `pdf()`
(`winget install Graphviz.Graphviz` sous Windows). Les méthodes `dot()`, `tikz()`, `latex()` et
`animate()` n'en ont pas besoin.

> Les dépendances sont déclarées explicitement (`automata-lib==9.2.0`, `coloraide`, `pygraphviz`,
> `graphviz`, `pillow`) et non via `automata-lib[visual]` : cet extra installe aussi `manim`, inutile
> ici et qui entre en conflit avec `pygraphviz` sous Windows (DLL zlib/cairo/png).

## Démarrage rapide

```python
from automata_extensions.fa import ExtendedDFA

d = ExtendedDFA(                      # mots sur {a,b} dont le nombre de a est multiple de 3
    states={"0", "1", "2"}, input_symbols={"a", "b"},
    transitions={"0": {"a": "1", "b": "0"}, "1": {"a": "2", "b": "1"}, "2": {"a": "0", "b": "2"}},
    initial_state="0", final_states={"0"},
)
d.run("aaab")            # '0 → 1 → 2 → 0 → 0 → accept'
d.to_regex_optimum()     # '(ab*ab*a|b)*'
d.minimize().is_minimal()                  # True
d.reverse().determinize().minimize().is_equivalent(d)   # True (chaînage)
d.distinguishing_word(ExtendedDFA.from_suffix({"a", "b"}, "ab"))   # '' (mot contre-exemple)
```

![compteur](docs/images/compteur.svg)

Une visite guidée complète : `python examples/demo.py`. Les figures de ce dossier sont régénérées par
`python examples/make_figures.py`.

Le code de départ du projet reste valide : `from automata_extended import DFAPlus` (même nom, même
méthode `export_image`) ; `DFAPlus` est maintenant un `ExtendedDFA`, donc `minimize()` et
`print_pair_table()` sont réellement implémentées.

