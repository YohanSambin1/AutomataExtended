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

## Tout essayer, dans l'ordre

```bash
python examples/tour.py                 # visite guidée de toutes les fonctionnalités (9 parties)
python examples/tour.py --pause         # idem, en attendant Entrée entre deux parties
python examples/tour.py --no-gui        # sans la fenêtre 3D interactive
python examples/tour.py --software      # rendu logiciel Panda3D si OpenGL pose problème
python -m pytest                        # tous les tests automatiques
python -m pytest tests/test_visualisation_3d.py tests/test_visualisation_3d_panda.py   # la vue 3D
python examples/demo.py                 # version courte
python examples/make_figures.py         # régénère les images de docs/images
```

La visite écrit ses fichiers (DOT, TikZ, SVG, PNG, PDF, HTML, vues 3D) dans `examples/output/`.
Les parties : 1 parcours/analyse, 2 DFA et relations, 3 minimisation/monoïdes, 4 NFA et opérations,
5 expressions régulières, 6 grammaires, 7 `Language` et exercices, 8 visualisation, 9 vue 3D.

## Architecture

```text
src/
  automata_extensions/
    fa/
      base.py              ExtendedFA   (≈ 95 % des algorithmes, écrits une seule fois)
      dfa.py nfa.py gnfa.py  ExtendedDFA / ExtendedNFA / ExtendedGNFA
      convert.py           as_nfa / as_dfa (objets automata-lib ou étendus → étendus)
      mixins/
        core.py            primitives : cache, vue graphe, ε-fermeture, input_parameters, copy
        analyse.py         parcours, accessibilité, SCC, cycles, vide/fini, mots les plus courts
        deterministe.py    (DFA) complétion, complémentaire, produit, minimisation, monoïdes…
        non_deterministe.py (NFA) ε-fermeture, déterminisation, ε-suppression, Thompson
        operations.py      réunion, concaténation, étoile, miroir, produit synchronisé, Brzozowski…
        conversions.py     automate → regex (élimination d'états, Arden, variantes « optimum »)
        grammaire.py       automate ↔ grammaire régulière, arbre de dérivation
        visualisation.py   DOT, SVG/PNG/PDF, TikZ, LaTeX, animation HTML
        visualisation_3d.py show_3d(), render_3d(), layout_3d() (Panda3D, optionnel)
    regex/                 AST, parseur, dérivées, Glushkov, Thompson, lemme d'Arden
    grammar/               grammaires (régulières → non restreintes), parseur, arbres, PDA
    layout3d.py            placement 3D des états (force-directed, sans Panda3D)
    viz3d.py               scène, rendu PNG hors écran et fenêtre interactive (Panda3D)
    algebra.py             monoïdes de transitions / syntactique, partition de Myhill–Nerode
    language.py            interface Language indépendante de la représentation
    exercises.py           génération d'exercices avec correction automatique
    utils/                 patches (bug cached_method), erreurs silencieuses, noms d'états
  automata_extended/       code de départ (DFAPlus)
tests/                     pytest (voir plus bas)
```

```python
class ExtendedFA(AnalyseMixin, ConversionMixin, GrammaireMixin, OperationsMixin,
                 VisualisationMixin, CoreMixin, FA): ...
class ExtendedDFA(DeterministeMixin, ExtendedFA, DFA): ...
class ExtendedNFA(GrammaireNFAMixin, NonDeterministeMixin, ExtendedFA, NFA): ...
class ExtendedGNFA(ExtendedFA, GNFA): ...
```

Règles des mixins : pas de `__init__`, pas d'état interne, nom en `XxxMixin`, placés **avant** la
classe d'automata-lib (ils masquent donc volontairement ses méthodes homonymes). Un résultat de
calcul coûteux est mis en cache dans l'instance (`_memo`) ; c'est sûr car l'automate est immuable, et
une copie repart avec un cache vide.

## Conventions

| Sujet | Règle |
|---|---|
| Retour | transformation → nouvel automate étendu ; calcul → `frozenset`/`list`/`str`/`bool` |
| Noms | calculs `accessible_states()`, `trim()` ; prédicats `is_*` ; conversions `to_*` |
| Collisions avec automata-lib | `predecessors_graph`/`successors_graph`, `left_quotient_word`/`right_quotient_word` (les originaux travaillent sur des mots ou des automates) |
| Alphabets différents | `ValueError` (sauf `synchronized_product` et `union` NFA) |
| DFA partiels | gérés partout (`allow_partial=True` ; le puits est implicite) |
| Erreurs « normales » | `NotStronglyRegularError` s'affiche sur une ligne, sans traceback |

## Explication des algorithmes (complexités : voir `REQUIREMENTS.md`)

**Parcours et analyse.** BFS (file) et DFS (pile explicite, ou récursif) donnent l'accessibilité ;
les coaccessibles sont les mêmes parcours sur le graphe renversé depuis les états finaux. Les
composantes fortement connexes utilisent Tarjan en version itérative. Un cycle est une arête de
retour pendant un DFS (couleurs « en cours / terminé »). Le langage est *vide* si aucun état
accessible n'est final, *infini* si une composante utile contient une arête étiquetée par une
**lettre** (un cycle d'ε-transitions seules ne rend pas le langage infini).

**Complétion, complémentaire, produit.** On ajoute un puits, puis on échange finaux/non-finaux :
oublier de compléter est l'erreur classique. Le produit est construit paresseusement (paires
accessibles) ; réunion, intersection, différence ne changent que la règle « paire finale ». Inclusion :
`L₁ ∩ ¬L₂` vide ; égalité : double inclusion ; mot contre-exemple : plus court mot de la différence
symétrique.

**Minimisation.** Table des paires distinguables : ronde 0 (un final, un non-final), puis une paire
est marquée si une lettre l'envoie sur une paire déjà marquée. Les paires jamais marquées forment les
classes de Myhill–Nerode ; `pair_table_str(show_round=True)` affiche la ronde de chaque marquage.
Brzozowski : renverser/déterminiser deux fois. Monoïde syntactique : monoïde de transformations de
l'automate minimal complet.

| avant | après `minimize()` |
|---|---|
| ![avant](docs/images/minimisation_avant.svg) | ![après](docs/images/minimisation_apres.svg) |

**ε-NFA.** ε-fermeture (BFS sur les ε-transitions), déterminisation par sous-ensembles (seuls les
sous-ensembles accessibles sont construits ; ∅ est un puits explicite), suppression des ε
(`δ'(q,a) = fermeture(δ(fermeture(q), a))`), construction de Thompson :

![Thompson de (a|b)*a](docs/images/thompson.svg)

![déterminisé](docs/images/thompson_determinise.svg)

**Automate → expression régulière.** Élimination d'états (états ajoutés : un initial et un final
neufs ; on retire chaque état en recollant `R(i,q) R(q,q)* R(q,j)`), ou système d'équations résolu
par Gauss–Jordan + lemme d'Arden (`X = AX | B ⇒ X = A*B`). Les variantes `*_optimum` essaient
plusieurs ordres d'élimination et simplifient l'AST (`(ab*ab*a|b)*` au lieu d'une expression de 50
caractères).

**Expressions régulières.** `derivative(a)` (dérivée de Brzozowski) et `matches(mot)` ;
`to_brzozowski_dfa()` : automate des dérivées, fini grâce à la normalisation ACI de l'union ;
`firstpos/lastpos/followpos` et `to_dfa()` : construction directe d'Aho–Sethi–Ullman ;
`simplify()` : règles algébriques sur l'AST jusqu'au point fixe.

**Grammaires.** Automate ↔ grammaire linéaire à droite (une variable par état). `Grammar.parse(mot)`
cherche un arbre de dérivation par point fixe sur les facteurs `(A, i, j)` : il traite sans cas
particulier ε, productions unitaires et récursivité gauche. `grammar_to_regex` est correct sur les
grammaires « fortement régulières » (composantes récursives linéaires du même côté) et refuse le reste
avec une explication, car la régularité d'une grammaire algébrique est indécidable.
`Grammar.simplify()` : symboles inutiles, ε, productions unitaires, fusion de non-terminaux
équivalents (raffinement de partition).

![arbre de dérivation de aabb](docs/images/arbre_derivation.svg)

**Produit synchronisé.** Une lettre commune est lue par les deux automates à la fois, une lettre
propre n'avance que son automate, les ε sont privées. Même alphabet : intersection ; alphabets
disjoints : mélange (shuffle).

![machine à café](docs/images/produit_synchronise.svg)

**Vue 3D (Panda3D).** Un automate peut être affiché en trois dimensions : états = sphères (les
états finaux ont une coque dorée), transitions = flèches étiquetées (courbes quand la transition
inverse existe, boucles en cercle), flèche verte pour l'état initial. Le placement est un
*force-directed* 3D déterministe, aligné sur ses axes principaux avec l'état initial à gauche.

```bash
pip install panda3d            # ou : pip install -e ".[3d]"
```

```python
d.show_3d()                    # fenêtre interactive (bloque jusqu'à Échap)
d.show_3d("aab")               # + exécution pas à pas : espace / retour arrière, états actifs en jaune
d.render_3d("vue.png", word="aab", step=2, azimuth=-25, elevation=22)   # PNG, sans fenêtre
d.layout_3d()                  # {état: (x, y, z)} — marche sans Panda3D
```

Commandes : glisser = tourner, molette = zoom, flèches = tourner, `R` = vue initiale, `S` = rotation
lente, `Échap` = quitter. `render_3d` n'ouvre aucune fenêtre (OpenGL si disponible, sinon le moteur de
rendu logiciel de Panda3D) ; `software=True` (pour `show_3d` comme pour `render_3d`) force ce moteur —
à essayer si la fenêtre ne s'ouvre pas ou si le pilote OpenGL pose problème.

![vue 3D de (a|b)*abb](docs/images/vue_3d.png)

**Animation.** `d.animate("aab", path="a.html")` produit une page HTML autonome (SVG intégré, sans
Graphviz) avec boutons précédent / suivant / lecture, les états actifs étant surlignés
([exemple](docs/images/animation_aab.html)).

## Tests

```bash
python -m pytest            # tests/ ; ajouter --cov=automata_extensions pour la couverture
```

* Les cinq tests du sujet : `tests/test_dfa_algorithms.py` (accessible, trim, complete, equivalence, run).
* Chaque algorithme est vérifié sur : cas nominal, automate vide, automate à un état, états
  inaccessibles, états puits, plusieurs composantes.
* **automata-lib sert d'oracle indépendant** : sur des automates aléatoires, minimisation, opérations
  booléennes, déterminisation, regex, quotients… sont comparées à la bibliothèque ou à un calcul
  brut sur tous les mots jusqu'à une longueur donnée.
* `tests/test_requirements.py` vérifie que chacun des 62 objectifs pointe vers une méthode existante,
  documentée, avec sa complexité.

Style : `black` (100 colonnes) et `ruff` (PEP 8) sans avertissement.

## Limites connues

* `ExtendedGNFA` : analyses et conversions en regex disponibles ; les transformations qui rendent un
  automate de même forme (`trim`, `induced_subautomaton`) lèvent `TypeError` (appeler `to_nfa()`
  d'abord).
* `grammar_to_pda().accepts_input(mot)` peut ne pas terminer sur un mot *rejeté* avec une grammaire
  récursive à gauche (la pile grandit par ε-transitions) ; utiliser `pda_trace(..., max_steps=...)`.
* Les symboles d'entrée doivent être des caractères simples non réservés pour écrire une regex
  (`* | ( ) ? + . & ^ { } [ ]`, espace, `\`) : sinon `to_regex*` lève `ValueError`.
* Vue 3D : une seule fenêtre Panda3D par processus (`RuntimeError` sinon) et `show_3d()` bloque
  jusqu'à sa fermeture — dans un notebook, préférer `render_3d()` ; la police intégrée est ASCII
  (`ε` s'affiche `eps`) ; une boucle est un cercle dans un plan, qui s'aplatit quand on la regarde de
  profil (tourner la caméra).
* Testé avec Python 3.12 ; déclaré `>=3.9`.
