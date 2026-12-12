import torch
import torch.nn as nn
import numpy as np

# Re-déclaration de l'architecture pour que PyTorch puisse mapper les poids
class DQNAwalé(nn.Module):
    def __init__(self):
        super(DQNAwalé, self).__init__()
        # Entrée : 12 cases + 2 scores = 14 neurones
        self.fc1 = nn.Linear(14, 128)
        self.fc2 = nn.Linear(128, 64)
        # Sortie : 6 coups possibles (0 à 5 pour le camp actif)
        self.output = nn.Linear(64, 6)

    def forward(self, x):
        x = torch.relu(self.fc1(x))
        x = torch.relu(self.fc2(x))
        return self.output(x)

# Instance globale du modèle (ici configuré pour remplacer le joueur A / Ordinateur)
modele_dqn = DQNAwalé()
modele_charge = False

def initialiser_ia(path_modele="agentA_awale.pth"):
    """Charge les poids entraînés du modèle DQN."""
    global modele_dqn, modele_charge
    try:
        # On charge uniquement le dictionnaire d'états (state_dict) sauvegardé
        checkpoint = torch.load(path_modele)
        modele_dqn.load_state_dict(checkpoint['model_state_dict'])
        modele_dqn.eval()  # Passage en mode évaluation (pas de gradient)
        modele_charge = True
        print(f" IA DQN chargée avec succès depuis {path_modele} !")
    except Exception as e:
        print(f" Impossible de charger l'IA ({e}). Le joueur naïf sera utilisé par défaut.")
        modele_charge = False

def recuperer_meilleur_coup_dqn(plateau, tour, pointA, pointB):
    """
    Formate l'état du jeu, interroge le réseau DQN et retourne l'index absolu 
    du coup choisi (0 à 5 pour le joueur A / Ordinateur).
    """
    global modele_dqn, modele_charge
    
    # Si le fichier .pth n'a pas pu être chargé, sécurité : retour None
    if not modele_charge:
        return None

    # 1. Construction du vecteur d'état identique à l'entraînement (14 éléments)
    etat = plateau + [pointA, pointB]
    etat_tensor = torch.FloatTensor(etat).unsqueeze(0)

    # 2. Détermination des coups légaux pour le Joueur A (index 0 à 5)
    # L'ordinateur joue dans le camp A (cases 0 à 5) dans awale_main
    coups_valides = [i for i in range(6) if plateau[i] > 0]
    
    if not coups_valides:
        return None

    # 3. Prédiction du réseau de neurones
    with torch.no_grad():
        q_values = modele_dqn(etat_tensor).numpy()[0]

    # 4. Masquage des actions invalides
    masked_q_values = np.full(6, -np.inf)
    for c in coups_valides:
        masked_q_values[c] = q_values[c]

    # 5. Extraction de l'action relative optimale (0 à 5)
    action_relative = np.argmax(masked_q_values)
    
    # L'action relative correspond à l'index absolu pour le joueur A
    return int(action_relative)

