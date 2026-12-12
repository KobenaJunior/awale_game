import os
import random
import signal
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from collections import deque


# Configuration GPU si existant et definition du chemin pour les checkpoint
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
checkpoint_path = "checkpoint_entrainement.pth"  # fichier de reprise (les 2 agents + état complet)
save_every = 50 # sauvegarde du checkpoint tous les N épisodes
batch_size = 64 # plus grand batch = meilleur usage du GPU

# Une version separé du moteur pour l'entrainement
class MoteurAwale:
    def jeu(self, plateau, tour, pointA, pointB, idx):
        self.plateau = list(plateau)  # Copie pour éviter les effets de bord
        self.tour = tour
        self.pointA = pointA
        self.pointB = pointB
        self.last_index = []

        is_joueur_A = (self.tour % 2 == 0)
        camp = range(0, 6) if is_joueur_A else range(6, 12)

        if idx not in camp or self.plateau[idx] == 0:
            return None, None, None, None

        lst_indx, point_gagne = self.distribution(idx, camp)

        if is_joueur_A: self.pointA += point_gagne
        else: self.pointB += point_gagne

        return self.plateau, self.pointA, self.pointB, lst_indx

    def capture(self, index):
        point = 0
        if index in range(0, 6): table = range(0, index + 1)
        elif index in range(6, 12): table = range(6, index + 1)
        else: return 0

        for i in table[::-1]:
            if self.plateau[i] in range(2, 4):
                point += self.plateau[i]
                self.plateau[i] = 0
            else: break
        return point

    def distribution(self, index, intervalle):
        index_initial = index
        pions = self.plateau[index]
        self.plateau[index] = 0

        current_idx = index
        for _ in range(pions):
            current_idx = (current_idx + 1) % 12
            # Règle d'Awalé : on saute la case de départ si on fait un tour complet
            if current_idx == index_initial: current_idx = (current_idx + 1) % 12
            self.plateau[current_idx] += 1

        last_index = current_idx

        p = 0
        if last_index not in intervalle and self.plateau[last_index] in range(2, 4): p = self.capture(last_index)

        self.last_index.append(last_index)
        return self.last_index[0], p

# Architecture basique du reseau de neurone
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

# Agent "intelligent"
class AgentAwale:
    def __init__(self, id_joueur):
        self.id_joueur = id_joueur  # 0 pour Joueur A, 1 pour Joueur B
        self.model = DQNAwalé().to(device) # modèle sur GPU
        self.optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.memory = deque(maxlen=2000)
        self.gamma = 0.95
        self.epsilon = 1.0  # Taux d'exploration initial
        self.epsilon_min = 0.01 #0.05
        self.epsilon_decay = 0.995

    # Sauvegarde / chargement
    def sauvegarder(self, path):
        """Export léger (poids + epsilon), compatible avec ia_dqn_loader.py."""
        poids_cpu = {k: v.detach().cpu() for k, v in self.model.state_dict().items()}
        torch.save({
            'model_state_dict': poids_cpu,
            'epsilon': self.epsilon
        }, path)
        print("Agent sauvegardé avec succès sous :", path)

    def charger(self, path):
        checkpoint = torch.load(path, map_location=device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.epsilon = checkpoint['epsilon']
        print("Agent chargé avec succès depuis:", path)

    def etat_complet(self):
        """Tout ce qu'il faut pour reprendre l'entraînement à l'identique."""
        return {
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'epsilon': self.epsilon,
            'memory': list(self.memory),
        }

    def restaurer_etat_complet(self, etat):
        self.model.load_state_dict(etat['model_state_dict'])
        self.optimizer.load_state_dict(etat['optimizer_state_dict'])
        self.epsilon = etat['epsilon']
        self.memory = deque(etat['memory'], maxlen=self.memory.maxlen)

    # Décision
    def choisir_action(self, etat, plateau_actuel):
        offset = 0 if self.id_joueur == 0 else 6
        coups_valides = [i for i in range(6) if plateau_actuel[offset + i] > 0]

        if not coups_valides: return random.randint(0, 5)  # Coup de secours par défaut

        if np.random.rand() <= self.epsilon: return random.choice(coups_valides)

        etat_tensor = torch.tensor(etat, dtype=torch.float32, device=device).unsqueeze(0)
        with torch.no_grad():
            q_values = self.model(etat_tensor).cpu().numpy()[0]

        masked_q_values = np.full(6, -np.inf)
        for c in coups_valides: masked_q_values[c] = q_values[c]

        return int(np.argmax(masked_q_values))

    def stocker_experience(self, etat, action, recompense, etat_suivant, termine):
        self.memory.append((etat, action, recompense, etat_suivant, termine))

    # Apprentissage (vectorisé, sur GPU)
    def entrainer(self, batch_size=batch_size):
        if len(self.memory) < batch_size: return

        batch = random.sample(self.memory, batch_size)
        etats, actions, recompenses, etats_suivants, termines = zip(*batch)

        etats = torch.tensor(np.array(etats), dtype=torch.float32, device=device)
        actions = torch.tensor(actions, dtype=torch.int64, device=device).unsqueeze(1)
        recompenses = torch.tensor(recompenses, dtype=torch.float32, device=device)
        etats_suivants = torch.tensor(np.array(etats_suivants), dtype=torch.float32, device=device)
        termines = torch.tensor(termines, dtype=torch.float32, device=device)

        # Q(s, a) prédit pour l'action jouée
        q_pred = self.model(etats).gather(1, actions).squeeze(1)

        # Cible de Bellman : r + gamma * max Q(s') (nul si état terminal)
        with torch.no_grad():
            q_suivant = self.model(etats_suivants).max(dim=1).values
            cible = recompenses + self.gamma * q_suivant * (1.0 - termines)

        loss = F.mse_loss(q_pred, cible)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

        if self.epsilon > self.epsilon_min: self.epsilon *= self.epsilon_decay

# checkpoint: reprise de l'entrainement
def sauvegarder_checkpoint(path, agentA, agentB, episode_suivant, victoires_A, victoires_B):
    etat = {
        'episode_suivant': episode_suivant,
        'victoires_A': victoires_A,
        'victoires_B': victoires_B,
        'agentA': agentA.etat_complet(),
        'agentB': agentB.etat_complet(),
        'rng': {
            'python': random.getstate(),
            'numpy': np.random.get_state(),
            'torch': torch.get_rng_state(),
            'cuda': torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
        },
    }
    # Écriture atomique : un crash pendant la sauvegarde ne corrompt pas l'ancien checkpoint
    tmp = path + ".tmp"
    torch.save(etat, tmp)
    os.replace(tmp, path)


def charger_checkpoint(path, agentA, agentB):
    # weights_only=False : le checkpoint contient la mémoire de replay et les états RNG
    # (fichier produit par ce script, donc de confiance)
    ckpt = torch.load(path, map_location=device, weights_only=False)
    agentA.restaurer_etat_complet(ckpt['agentA'])
    agentB.restaurer_etat_complet(ckpt['agentB'])

    rng = ckpt.get('rng')
    if rng:
        random.setstate(rng['python'])
        np.random.set_state(rng['numpy'])
        torch.set_rng_state(rng['torch'].cpu())
        if rng.get('cuda') is not None and torch.cuda.is_available():
            try:
                torch.cuda.set_rng_state_all([s.cpu() for s in rng['cuda']])
            except Exception:
                pass  # nombre de GPU différent : sans gravité

    return ckpt['episode_suivant'], ckpt['victoires_A'], ckpt['victoires_B']

# Auto-affrontement (self-play)
def entrainer_agents(episodes=700, checkpoint_path=checkpoint_path, reprendre=True):
    moteur = MoteurAwale()
    agentA = AgentAwale(id_joueur=0)
    agentB = AgentAwale(id_joueur=1)

    ep_debut = 0
    victoires_A = 0
    victoires_B = 0

    if reprendre and os.path.exists(checkpoint_path):
        ep_debut, victoires_A, victoires_B = charger_checkpoint(checkpoint_path, agentA, agentB)
        print(f"Checkpoint trouvé : reprise à l'épisode {ep_debut + 1}/{episodes} "
              f"(epsilon A = {agentA.epsilon:.3f})")
    else:
        print("Aucun checkpoint : démarrage d'un nouvel entraînement.")

    print(f"Calcul sur : {device}")

    # Ctrl+C et SIGTERM déclenchent une sauvegarde propre
    def _arret(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _arret)

    ep = ep_debut
    try:
        for ep in range(ep_debut, episodes):
            plateau = [4] * 12
            pointA, pointB = 0, 0
            tour = 0
            termine = False

            while not termine:
                etat_courant = plateau + [pointA, pointB]
                is_tour_A = (tour % 2 == 0)
                agent_actif = agentA if is_tour_A else agentB

                action_relative = agent_actif.choisir_action(etat_courant, plateau)
                action_absolue = action_relative if is_tour_A else (action_relative + 6)

                nouveau_plateau, n_pointA, n_pointB, _ = moteur.jeu(
                    plateau, tour, pointA, pointB, action_absolue)

                # Coup illégal : pénalité et fin de l'épisode
                if nouveau_plateau is None:
                    agent_actif.stocker_experience(etat_courant, action_relative, -10, etat_courant, True)
                    break

                if is_tour_A:
                    recompense = n_pointA - pointA
                    pointA = n_pointA
                else:
                    recompense = n_pointB - pointB
                    pointB = n_pointB

                plateau = nouveau_plateau
                tour += 1

                if pointA >= 25 or pointB >= 25 or sum(plateau) < 6:
                    termine = True

                etat_suivant = plateau + [pointA, pointB]

                if termine:
                    if pointA > pointB:
                        recompense_A, recompense_B = 50, -50
                        victoires_A += 1
                    elif pointB > pointA:
                        recompense_A, recompense_B = -50, 50
                        victoires_B += 1
                    else:
                        recompense_A, recompense_B = 0, 0

                    agentA.stocker_experience(etat_courant, action_relative if is_tour_A else 0,
                                              recompense_A, etat_suivant, True)
                    agentB.stocker_experience(etat_courant, action_relative if not is_tour_A else 0,
                                              recompense_B, etat_suivant, True)
                else:
                    agent_actif.stocker_experience(etat_courant, action_relative, recompense,
                                                   etat_suivant, False)

                agent_actif.entrainer(batch_size=batch_size)

            if (ep + 1) % 50 == 0:
                print(f"Épisode {ep+1}/{episodes+ep_debut} | Victoires A: {victoires_A} - B: {victoires_B} "
                      f"| Epsilon A: {agentA.epsilon:.2f}")
                victoires_A, victoires_B = 0, 0

            if (ep + 1) % save_every == 0:
                sauvegarder_checkpoint(checkpoint_path, agentA, agentB, ep + 1, victoires_A, victoires_B)
                print(f"  -> checkpoint sauvegardé (épisode {ep+1})")

    except KeyboardInterrupt:
        # L'épisode en cours est inachevé : on repartira du début de cet épisode
        print(f"\nInterruption : sauvegarde du checkpoint (reprise à l'épisode {ep + 1}).")
        sauvegarder_checkpoint(checkpoint_path, agentA, agentB, ep, victoires_A, victoires_B)
        raise SystemExit(0)

    # Checkpoint final (permet aussi de prolonger l'entraînement plus tard)
    sauvegarder_checkpoint(checkpoint_path, agentA, agentB, episodes, victoires_A, victoires_B)
    return agentA, agentB


if __name__ == "__main__":
    print("debut de l'entrainement global....")
    agentA, agentB = entrainer_agents(episodes=2500)
    print("fin de l'entrainement, merci.")

    agentA.sauvegarder("agentA_awale.pth")
    agentB.sauvegarder("agentB_awale.pth")
