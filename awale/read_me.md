<!-- Par koffikobenajunior@gmail.com -->
# Warning: un soucis apparait dans la conception du moteur, lors de certaines captures en bords particulièrement le decompte des pions capturées et de ceux restant ne correspond pas

# Objectif : Implementer des modèles IA de type DQN / Negamax pour le jeu de plateau *awale* (le tout lier à une interface graphique)

<!--Implementation du jeu de plateau "Awale" VS ordinateur-->

## Execution
- Python 3.8+

```bash
pip install -r requirements.txt
```

### Entrainement
```bash
python DQN/training_qlearning.py # Demarre l'entrainement du modèle DQN et sauvegarde la progression
```

### Lancement
````bash
python main.py 

# Demarre le jeu avec DQN si un modèle existe, sinon utilise Negamax 
# Si l'entrainement à été lancé et interrompu, le modèle pas encore totalement entrainé sera utilisé,
````
- pour changer manuellement le type de modèle il vous suffit de supprimer la fonction `on_start()` contenue dans la classe `DemoApp()` ou simplement la ligne `initialiser_ia()`

## ARCHITECTURE:
```
awale_dqn_negamax/
├── main.py # programme principale
├── moteur.py # moteur de jeu
├── kv_file.py  # interface graphique en kivy
├── requirements.txt # dependances
├── regle_du_jeu.md # règle du jeu                  
├── assets/
│   ├── one.jpg  # image de fond du plateau, 
├── Negamax_/
│   ├── Negamax.py # implementation de l'algorithme Negamax en python
├── DQN
├── ├── checkpoint_entrainement.pth # checkpoint d'entrainement pour permettre la reprise ulterieur de l'entrainement
├── ├── agentA_awale.pht , agentB_awale.pht # agents "intelligent" entrainé ou en cours d'entrainement
├── ├── ia_dqn_loader.py       # charge l'agent "intelligent" et determine les meilleurs coups
├── ├── training_qlearning.py # lance l'entrainement de l'agent
└── 
```

## Explication Mathematique:
	- un agent execute une action A en fonction de l'etat S et d'une fonction Q
	- il en resulte un nouvelle etat s' et une recompense r 
	agent -> A(s,Q(x)) return s',r
	- le Qlearning se fait sur la base d'un environement vierge, l'agent effectue une action dans celui-ci et ressort une recompense imediate qui est un nombre réel defini par le devellopeur

``

### Presentation du jeu et du problème:

L'Awalé est un jeu de société combinatoire abstrait à informations complètes, comparé aux autres jeux de sociétés les plus connus comme les échecs, son espace d'états est beaucoup plus restreint (environ $10^{11}$ configurations possibles), ce qui en fait un candidat idéal pour l'application des algorithmes d'apprentissage par renforcement (Reinforcement Learning - RL) sans surcoût d'infrastructure géante.

En s'orientant vers le DQN, nous avons le choix entre deux grandes familles d'algorithmes pour la conception d'un agent d'apprentissage pour ce jeu.

*Le Q-learning Tabulaire*: Il souffre de la dimensionnalité (sollicite de trop grand espace de calcule)

*Le Deep Q-Learning (DQN)*: utilise un réseau de neurone pour géneraliser les états (c'est cette architecture qui sera utilisé)


#### 1. Modélisation mathématique du problème (Processus de Décision Markovien - MDP)

L'interaction d'un agent avec notre moteur de jeu d'Awalé se formalise par le triplet $(espace des etats,espace des actions, fonctions de récompense)$ :

- **Espace des états** : Représenté par un vecteur de dimension 14. (Les 12 premières correspondent aux cases du plateau, les 2 dernières valeurs représentent respectivement le score cumulé du joueur A et du joueur B.

- **Espace des actions** : Un ensemble (discret) de 6 actions possibles par joueur. Les indices $[0, 1, 2, 3, 4, 5]$ pour le joueur A et $[6, 7, 8, 9, 10, 11]$ pour le joueur B.

- **Fonction de Récompense** : L'attribution des récompenses permet la convergence de l'IA. Pour l'Awalé, une fonction de récompense efficace se décompose en trois composantes :
  - *Immédiate* : Le nombre de pions capturés lors du coup (fourni par `point_gagne`).
  - *Pénalité d'invalidité* : Si l'agent choisit une case vide ou invalide, le moteur retourne `None`. On lui attribue alors une forte pénalité (ex: -10) pour lui apprendre les règles.
  - *Terminale* : À la fin de la partie (lorsqu'un joueur atteint 25 pions ou qu'aucun coup n'est possible), le gagnant reçoit une forte récompense et le perdant une forte pénalité.

#### 2. Architecture de l'Auto-Affrontement (Self-Play)

La méthodologie **Self-Play** consiste à instancier deux agents distincts :
1. **Initialisation** : On crée deux réseaux DQN, l'Agent A et l'Agent B. Au départ, leurs poids sont aléatoires; ils jouent donc de manière totalement chaotique.
2. **Simulation d'une partie (Épisode)** : 
   - L'Agent A observe l'état du plateau, choisit une action (case de 0 à 5).
   - Le moteur calcule la transition. Si l'action est valide, l'état change et le score de A augmente.
   - l'Agent B d'observe à son tour l'état inversé (du point de vue de son camp) et de joue (case de 6 à 11).
3. **Mise en mémoire (Experience Replay)** : Chaque transition (État, Action, Récompense, État Suivant, Terminé) est stockée dans un buffer.
4. **Optimisation** : Régulièrement, un sous-ensemble aléatoire de cette mémoire est extrait pour ajuster les poids du réseau via la descente de gradient, en utilisant l'équation de perte de Bellman.

---