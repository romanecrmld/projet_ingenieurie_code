# Critères d'étiquetage (à lire avant d'annoter)

Proposition du 6 novembre 2026, à valider par les annotateurs **avant** d'ouvrir l'échantillon. Elle répond au point 4.2 de [FRAGILITES.md](../reprise/qualite/FRAGILITES.md) : le premier échantillon a été classé sans critère écrit, et des articles du même genre ont reçu des étiquettes différentes (n°86 « n », n°14, 36 et 37 « y », tous des textes sur la guerre des États-Unis contre l'Iran).

**Une fois validés, ces critères ne changent plus pendant l'annotation.** Un cas non prévu se note « ? » (colonne `commentaire`) et se tranche à la fin, pour tous les cas du même genre à la fois.

## Question posée

> D'après le titre et l'adresse (et le début de l'article si besoin), cet article rapporte-t-il un **fait précis de conflit armé ou de violence armée**, qui s'est produit ou se produit **au lieu indiqué** ?

Étiquettes : `y` (oui), `n` (non), `?` (indécidable ou cas non prévu). Une seule étiquette par évènement.

## Oui (`y`)

1. Combats, frappes, bombardements, tirs d'artillerie ou de drones, attaques de missiles.
2. Attentats, attaques de groupes armés (jihadistes, milices, rebelles, bandes armées).
3. Enlèvements ou massacres commis par un groupe armé dans une zone de violence armée.
4. Opérations militaires annoncées ou menées (offensive, déploiement pour une opération, raid), si l'article en décrit une précise.
5. Un fait **récent** : en cas de doute, l'article date d'au plus quelques jours des faits (les colonnes date_event et date_detection sont dans le fichier).

## Non (`n`)

1. Faits divers et criminalité de droit commun (agression, vol, fusillade sans rapport avec un conflit, procès).
2. **Analyses, commentaires, tribunes, sondages et déclarations sur un conflit**, même si le conflit est réel (« où en est-on sur l'Iran », « la guerre reprendra-t-elle après les élections »). C'est la règle qui tranche les cas n°14, 36, 37 et 86 du premier échantillon : ils seraient tous `n`.
3. Diplomatie, négociations, sanctions, aide humanitaire, sans fait de violence précis.
4. Sport, culture, économie, bourse, catastrophes accidentelles (accident, crash), sauf si l'article est lié à une attaque.
5. Article sur un lieu sans rapport avec le conflit dont parle l'article (lieu manifestement mal placé) : `n`, et le noter dans `commentaire` (« lieu faux ») pour mesurer la relocalisation.

## Cas limites (`?` si l'article ne permet pas de décider)

- Essais de missiles et exercices militaires : `y` seulement s'ils sont présentés comme une menace immédiate ou un tir réel sur un territoire, sinon `n`.
- Violence armée non étatique (gangs armés en Haïti, cartels au Mexique, bandits au Nigeria) : `y` si l'article décrit une attaque ou un affrontement armé ; `n` si c'est une arrestation, une saisie ou un procès.
- Violences policières, manifestations réprimées : `n`, sauf usage de la force armée contre des civils décrit comme tel (`?`).
- Article mêlant un fait précis et une analyse : `y` si le fait précis est dans le titre.

## Procédure

1. **Deux annotateurs indépendants**, chacun dans sa colonne (`annotateur1`, `annotateur2`), sans se concerter ni ouvrir le fichier de clés. Si un seul annotateur est disponible, la mesure d'accord manquera : le dire dans le compte rendu.
2. **Règles gelées** : l'empreinte de `python/regles.py` est notée dans le fichier de clés. Ne rien modifier aux filtres, au score ni aux seuils avant la mesure.
3. **À l'aveugle** : le fichier à annoter ne contient ni score, ni strate, ni poids. Ne pas ouvrir `echantillon_validation_cles.csv` avant la fin.
4. **Lire l'article** (au moins le début) pour les cas douteux, et noter dans `commentaire` si l'étiquette vient du titre seul ou de la lecture.
5. Les désaccords se discutent **après** la mesure, et la version retenue est enregistrée dans une troisième colonne, sans écraser les deux premières.
6. Mesure : `python3 python/evaluer_validation.py calibrage/echantillon_validation.csv calibrage/echantillon_validation_cles.csv data/analyse/recent --colonne=annotateur1` (puis `annotateur2`).
