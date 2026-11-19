# automata-extended

Extension pédagogique de **automata-lib 9.2.0** : algorithmes sur les
automates finis, expressions régulières (dérivées de Brzozowski), grammaires, arbres de dérivation,
monoïde syntaxique, visualisation (DOT, SVG, TikZ, animation HTML) et génération d'exercices.

* La bibliothèque d'origine n'est **jamais modifiée** : tout est ajouté par héritage + mixins.
* Les 62 objectifs du §4.1 du sujet sont implémentés — voir [`REQUIREMENTS.md`](REQUIREMENTS.md)
  (objectif → méthode → complexité, tableau généré depuis les docstrings et vérifié par un test).
* Tous les automates restent **immuables** : une méthode ne modifie jamais `self`, elle renvoie un
  nouvel automate, ce qui permet de chaîner : `dfa.reverse().determinize().minimize().to_regex()`.

