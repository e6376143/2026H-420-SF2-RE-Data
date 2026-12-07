"""Mini-projet 3 : circuit électrique en série (fichier de départ).

L'utilisateur glisse des résistances de la réserve vers les trois
emplacements du circuit. Quand les trois emplacements sont occupés, le
circuit est fermé : l'application calcule la résistance totale,
l'intensité et la tension aux bornes de chaque résistance (loi d'Ohm),
anime les charges qui circulent dans le circuit à une vitesse
proportionnelle à l'intensité et trace un diagramme à barres pyqtgraph des
tensions.

Consignes :
- complétez les parties marquées « À COMPLÉTER » ;
- ne renommez aucune classe, méthode, attribut ou signal fourni, et ne
  modifiez pas le code fourni ;
- vous pouvez ajouter des imports et des méthodes privées (préfixées par _).

Tel quel, ce fichier s'exécute : il affiche les fils et la pile, mais pas
encore les emplacements ni la réserve, et rien ne réagit à la souris ni au
clavier.

Author:
    Hakim
"""

import math
import sys

import pyqtgraph as pg
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------------------
# Constantes imposées (ne pas modifier)
# ---------------------------------------------------------------------------

LARGEUR_SCENE = 800
HAUTEUR_SCENE = 500

# Boucle de fils (rectangle) : la charge parcourt la boucle dans le sens horaire
GAUCHE = 100
DROITE = 700
HAUT = 60
BAS = 300

# Pile placée sur le fil de gauche (borne + en haut)
PILE_Y_HAUT = 160
PILE_Y_BAS = 200

# Emplacements et composants
CENTRES_EMPLACEMENTS = [(250, HAUT), (400, HAUT), (550, HAUT)]
LARGEUR_COMPOSANT = 80
HAUTEUR_COMPOSANT = 30
SEUIL_AIMANTATION = 40   # distance maximale entre les centres pour aimanter

# Réserve
ZONE_RESERVE = QRectF(100, 350, 600, 120)
CENTRES_RESERVE = [(150 + 100 * i, 420) for i in range(6)]
VALEURS_RESERVE = [10, 22, 47, 100, 220, 470]

# Série normalisée E12, de 10 ohms à 820 ohms
VALEURS_E12 = [
    10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82,
    100, 120, 150, 180, 220, 270, 330, 390, 470, 560, 680, 820,
]

# Pile
TENSION_MIN = 1.5
TENSION_MAX = 12.0
PAS_TENSION = 0.5
TENSION_INITIALE = 9.0

# Animation des charges
NB_CHARGES = 12
RAYON_CHARGE = 5
INTERVALLE_MS = 30
FACTEUR_VITESSE = 50.0   # pixels par tic et par ampère
VITESSE_MAX = 10.0       # pixels par tic
PERIMETRE = 2 * (DROITE - GAUCHE) + 2 * (BAS - HAUT)

# Survol d'une résistance
COULEUR_SURVOL = "#d35400"
EPAISSEUR_SURVOL = 3

# Police imposée pour le texte de la scène
POLICE_SCENE = QFont("Arial", 10)

# Diagramme des tensions
POSITIONS_BARRES = [1, 2, 3]
LARGEUR_BARRE = 0.6
HAUTEUR_DIAGRAMME = 220

pg.setConfigOptions(antialias=True)


# ---------------------------------------------------------------------------
# Éléments graphiques
# ---------------------------------------------------------------------------

class Emplacement(QGraphicsRectItem):
    """Emplacement vide du circuit, pouvant recevoir une seule résistance.

    Attributes:
        occupant: La résistance qui occupe l'emplacement, ou None s'il est libre.
    """

    def __init__(self, centre_x: float, centre_y: float) -> None:
        """Crée l'emplacement centré sur (centre_x, centre_y).

        Args:
            centre_x: Abscisse du centre, dans la scène.
            centre_y: Ordonnée du centre, dans la scène.
        """
        super().__init__(
            -LARGEUR_COMPOSANT / 2, -HAUTEUR_COMPOSANT / 2,
            LARGEUR_COMPOSANT, HAUTEUR_COMPOSANT,
        )
        self.setPos(centre_x, centre_y)
        stylo = QPen(QColor("gray"), 2, Qt.PenStyle.DashLine)
        self.setPen(stylo)
        self.occupant = None

    def est_libre(self) -> bool:
        """Indique si l'emplacement peut recevoir une résistance.

        Returns:
            True si aucune résistance n'occupe l'emplacement.
        """
        return self.occupant is None


class Resistance(QGraphicsRectItem):
    """Résistance déplaçable à la souris, dont la valeur suit la série E12.

    Attributes:
        position_reserve: Position du centre de la résistance dans la réserve.
        indice_valeur: Indice de la valeur dans VALEURS_E12.
        emplacement: Emplacement occupé, ou None.
        texte: Texte enfant qui affiche la valeur (à créer).
    """

    def __init__(self, valeur: int, centre_x: float, centre_y: float) -> None:
        """Crée la résistance de valeur donnée, placée dans la réserve.

        Args:
            valeur: Valeur initiale en ohms, prise dans VALEURS_E12.
            centre_x: Abscisse du centre dans la réserve.
            centre_y: Ordonnée du centre dans la réserve.
        """
        super().__init__(
            -LARGEUR_COMPOSANT / 2, -HAUTEUR_COMPOSANT / 2,
            LARGEUR_COMPOSANT, HAUTEUR_COMPOSANT,
        )
        self.position_reserve = QPointF(centre_x, centre_y)
        self.setPos(self.position_reserve)
        self.setBrush(QBrush(QColor("#f2d7a0")))
        self.setPen(QPen(QColor("black"), 2))
        self.setZValue(2)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)

        self.indice_valeur = VALEURS_E12.index(valeur)
        self.emplacement = None

        # Survol (désactivé par défaut) et curseur affiché par Qt sur l'item
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        # Texte ENFANT : il suit la résistance ; sa position est locale
        self.texte = QGraphicsTextItem(self)
        self.texte.setFont(POLICE_SCENE)
        self._afficher_valeur()

    def hoverEnterEvent(self, event) -> None:
        """Met la bordure en évidence quand la souris entre sur la résistance.

        Bordure de couleur COULEUR_SURVOL et d'épaisseur EPAISSEUR_SURVOL.

        Args:
            event: L'événement de survol.
        """
        self.setPen(QPen(QColor(COULEUR_SURVOL), EPAISSEUR_SURVOL))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        """Rend à la bordure son apparence normale (noire, 2 px) quand la souris sort.

        Args:
            event: L'événement de survol.
        """
        self.setPen(QPen(QColor("black"), 2))
        super().hoverLeaveEvent(event)

    def valeur(self) -> int:
        """Donne la valeur actuelle de la résistance.

        Returns:
            La valeur en ohms (entier), lue dans VALEURS_E12.
        """
        return VALEURS_E12[self.indice_valeur]

    def _afficher_valeur(self) -> None:
        """Affiche la valeur dans le texte enfant, centrée sur le composant.

        Par exemple « 47 Ω ».
        """
        self.texte.setPlainText(f"{self.valeur()} Ω")
        # Le rectangle est centré sur l'origine locale (0, 0) : on recule le
        # texte de la moitié de sa largeur et de sa hauteur pour le centrer.
        # Le calcul est refait à chaque valeur, car « 560 Ω » est plus large
        # que « 47 Ω ».
        rect_texte = self.texte.boundingRect()
        self.texte.setPos(-rect_texte.width() / 2, -rect_texte.height() / 2)

    def changer_valeur(self, sens: int) -> None:
        """Passe à la valeur E12 suivante ou précédente, sans sortir de la série.

        Le texte affiché est mis à jour.

        Args:
            sens: Le sens, 1 (valeur suivante) ou -1 (valeur précédente).
        """
        nouvel_indice = self.indice_valeur + sens
        # Aux extrémités de la série (10 Ω et 820 Ω), l'appui est ignoré :
        # pas d'erreur et pas de retour au début de la liste
        if 0 <= nouvel_indice < len(VALEURS_E12):
            self.indice_valeur = nouvel_indice
            self._afficher_valeur()

    def placer_dans(self, emplacement: Emplacement) -> None:
        """Aimante la résistance sur l'emplacement et note qui occupe quoi.

        Le centre de la résistance se place au centre de l'emplacement ; la
        résistance retient son emplacement et l'emplacement retient son occupant.

        Args:
            emplacement: L'emplacement.
        """
        # Les deux items sont centrés sur leur origine :
        # même pos() = même centre
        self.setPos(emplacement.pos())
        self.emplacement = emplacement
        emplacement.occupant = self

    def liberer_emplacement(self) -> None:
        """Libère l'emplacement occupé par la résistance, s'il y en a un."""
        if self.emplacement is not None:
            self.emplacement.occupant = None
            self.emplacement = None

    def retourner_reserve(self) -> None:
        """Libère l'emplacement éventuel et replace la résistance dans la réserve."""
        self.liberer_emplacement()
        self.setPos(self.position_reserve)


class Charge(QGraphicsEllipseItem):
    """Charge électrique représentée par un petit disque sur la boucle."""

    def __init__(self) -> None:
        """Crée la charge, centrée sur son origine locale."""
        super().__init__(-RAYON_CHARGE, -RAYON_CHARGE, 2 * RAYON_CHARGE, 2 * RAYON_CHARGE)
        self.setBrush(QBrush(QColor("#f5c400")))
        self.setPen(QPen(QColor("#7a5c00"), 1))
        self.setZValue(1)


# ---------------------------------------------------------------------------
# Scène
# ---------------------------------------------------------------------------

class SceneCircuit(QGraphicsScene):
    """Scène contenant la pile, les fils, les emplacements, la réserve et les charges.

    Attributes:
        emplacements: Liste des trois emplacements, dans l'ordre R1, R2, R3.
        resistances: Liste des six résistances de la réserve.
        charges: Liste des charges animées.
        texte_tension: Texte qui affiche la tension, à côté de la pile.
    """

    def __init__(self) -> None:
        """Crée la scène et tous ses éléments."""
        super().__init__(0, 0, LARGEUR_SCENE, HAUTEUR_SCENE)
        self.setBackgroundBrush(QBrush(QColor("white")))
        self.emplacements = []
        self.resistances = []
        self.charges = []
        self._dessiner_fils_et_pile()
        self._creer_emplacements()
        self._creer_reserve()
        self._creer_charges()

    def _ajouter_texte(self, texte: str, x: float, y: float) -> QGraphicsTextItem:
        """Ajoute un texte à la scène, avec la police POLICE_SCENE.

        Args:
            texte: Le texte à afficher.
            x: Abscisse du coin supérieur gauche.
            y: Ordonnée du coin supérieur gauche.

        Returns:
            Le QGraphicsTextItem créé.
        """
        element = self.addText(texte, POLICE_SCENE)
        element.setPos(x, y)
        return element

    def _dessiner_fils_et_pile(self) -> None:
        """Dessine la boucle de fils, coupée aux emplacements et à la pile."""
        stylo = QPen(QColor("black"), 3)

        # Fil du haut, interrompu à chaque emplacement
        x_depart = GAUCHE
        for centre_x, _ in CENTRES_EMPLACEMENTS:
            self.addLine(x_depart, HAUT, centre_x - LARGEUR_COMPOSANT / 2, HAUT, stylo)
            x_depart = centre_x + LARGEUR_COMPOSANT / 2
        self.addLine(x_depart, HAUT, DROITE, HAUT, stylo)

        # Fils de droite et du bas
        self.addLine(DROITE, HAUT, DROITE, BAS, stylo)
        self.addLine(DROITE, BAS, GAUCHE, BAS, stylo)

        # Fil de gauche, interrompu par la pile
        self.addLine(GAUCHE, BAS, GAUCHE, PILE_Y_BAS - 10, stylo)
        self.addLine(GAUCHE, PILE_Y_HAUT + 10, GAUCHE, HAUT, stylo)

        # Pile : grande plaque (borne +) en haut, petite plaque (borne -) en bas
        self.addLine(GAUCHE - 25, PILE_Y_HAUT + 10, GAUCHE + 25, PILE_Y_HAUT + 10,
                     QPen(QColor("black"), 3))
        self.addLine(GAUCHE - 12, PILE_Y_BAS - 10, GAUCHE + 12, PILE_Y_BAS - 10,
                     QPen(QColor("black"), 6))
        self._ajouter_texte("+", GAUCHE - 40, PILE_Y_HAUT - 5)
        self._ajouter_texte("−", GAUCHE - 40, PILE_Y_BAS - 20)
        self.texte_tension = self._ajouter_texte("", GAUCHE + 35, PILE_Y_HAUT + 10)

    def _creer_emplacements(self) -> None:
        """Crée les trois emplacements et leurs étiquettes R1, R2, R3.

        Chaque emplacement est centré sur un point de CENTRES_EMPLACEMENTS,
        ajouté à la scène et à la liste self.emplacements. Son étiquette est un
        texte placé à (x du centre - 8, 20).
        """
        for numero, (centre_x, centre_y) in enumerate(CENTRES_EMPLACEMENTS, 1):
            emplacement = Emplacement(centre_x, centre_y)
            self.addItem(emplacement)
            self.emplacements.append(emplacement)
            self._ajouter_texte(f"R{numero}", centre_x - 8, 20)

    def _creer_reserve(self) -> None:
        """Dessine la zone de réserve et y crée les six résistances.

        Rectangle ZONE_RESERVE gris, 1 px, pointillé ; texte « Réserve » à
        5 pixels du coin supérieur gauche de la zone ; une résistance par
        valeur de VALEURS_RESERVE, centrée sur le point correspondant de
        CENTRES_RESERVE, ajoutée à la scène et à la liste self.resistances.
        """
        stylo = QPen(QColor("gray"), 1, Qt.PenStyle.DashLine)
        self.addRect(ZONE_RESERVE, stylo)
        self._ajouter_texte("Réserve", ZONE_RESERVE.left() + 5,
                            ZONE_RESERVE.top() + 5)
        centres_et_valeurs = zip(CENTRES_RESERVE, VALEURS_RESERVE)
        for (centre_x, centre_y), valeur in centres_et_valeurs:
            resistance = Resistance(valeur, centre_x, centre_y)
            self.addItem(resistance)
            self.resistances.append(resistance)

    def _creer_charges(self) -> None:
        """Crée les charges, invisibles tant que le circuit est ouvert."""
        for _ in range(NB_CHARGES):
            charge = Charge()
            charge.setVisible(False)
            self.addItem(charge)
            self.charges.append(charge)

    def afficher_tension(self, tension: float) -> None:
        """Affiche la tension de la pile dans self.texte_tension, par exemple « 9.0 V ».

        Args:
            tension: La tension en volts.
        """
        self.texte_tension.setPlainText(f"{tension:.1f} V")

    def est_ferme(self) -> bool:
        """Indique si le circuit est fermé.

        Returns:
            True si les trois emplacements sont occupés, sinon False.
        """
        for emplacement in self.emplacements:
            if emplacement.est_libre():
                return False
        return True

    def resistances_placees(self) -> list:
        """Donne les valeurs des résistances placées.

        À n'appeler que si le circuit est fermé.

        Returns:
            La liste des trois valeurs en ohms, dans l'ordre R1, R2, R3.
        """
        # La liste des emplacements est déjà dans l'ordre R1, R2, R3
        return [emplacement.occupant.valeur()
                for emplacement in self.emplacements]

    def emplacement_proche(self, resistance: Resistance) -> Emplacement | None:
        """Cherche l'emplacement sur lequel la résistance peut s'aimanter.

        Un emplacement convient si la distance entre son centre et celui de la
        résistance est inférieure ou égale à SEUIL_AIMANTATION.

        Args:
            resistance: La résistance.

        Returns:
            Le premier emplacement qui convient, ou None.
        """
        for emplacement in self.emplacements:
            # Les deux items sont centrés sur leur origine locale : x() et y()
            # donnent leurs centres. La distance entre les centres se calcule
            # avec Pythagore : math.hypot(dx, dy) = racine de (dx² + dy²).
            distance = math.hypot(resistance.x() - emplacement.x(),
                                  resistance.y() - emplacement.y())
            if distance <= SEUIL_AIMANTATION:
                return emplacement
        return None

    def resistance_selectionnee(self) -> Resistance | None:
        """Donne la résistance sélectionnée.

        Returns:
            La résistance sélectionnée, ou None si aucune ne l'est.
        """
        for item in self.selectedItems():
            if isinstance(item, Resistance):
                return item
        return None


# ---------------------------------------------------------------------------
# Vue
# ---------------------------------------------------------------------------

class VueCircuit(QGraphicsView):
    """Vue de la scène qui traduit la souris et le clavier en signaux."""

    resistance_relachee = pyqtSignal()
    valeur_a_changer = pyqtSignal(int)
    resistance_a_retirer = pyqtSignal()
    tension_a_changer = pyqtSignal(int)
    selection_a_deplacer = pyqtSignal(int)

    def __init__(self, scene: SceneCircuit) -> None:
        """Crée la vue de la scène, sans barres de défilement.

        Args:
            scene: La scène du circuit.
        """
        super().__init__(scene)
        self.setObjectName("vue_circuit")
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def mouseReleaseEvent(self, event) -> None:
        """Laisse Qt terminer le glisser, puis signale le relâchement du bouton gauche.

        Args:
            event: L'événement souris.
        """
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.resistance_relachee.emit()

    def keyPressEvent(self, event) -> None:
        """Émet le signal correspondant à la touche appuyée.

        + et - : valeur_a_changer(1 ou -1) ; Suppr : resistance_a_retirer ;
        flèches haut et bas : tension_a_changer(1 ou -1) ; Tab :
        selection_a_deplacer(1) ; Échap : plus aucune sélection dans la scène.
        Les autres touches sont transmises à la méthode parente.

        Args:
            event: L'événement clavier.
        """
        touche = event.key()
        if touche == Qt.Key.Key_Plus:
            self.valeur_a_changer.emit(1)
        elif touche == Qt.Key.Key_Minus:
            self.valeur_a_changer.emit(-1)
        elif touche == Qt.Key.Key_Delete:
            self.resistance_a_retirer.emit()
        elif touche == Qt.Key.Key_Up:
            self.tension_a_changer.emit(1)
        elif touche == Qt.Key.Key_Down:
            self.tension_a_changer.emit(-1)
        elif touche == Qt.Key.Key_Tab:
            self.selection_a_deplacer.emit(1)
        elif touche == Qt.Key.Key_Escape:
            # Échap : la vue vide elle-même la sélection de sa scène
            self.scene().clearSelection()
        else:
            # Touche non gérée : traitement par défaut
            super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# Fenêtre principale
# ---------------------------------------------------------------------------

class FenetreCircuit(QWidget):
    """Fenêtre principale : scène du circuit, résultats et animation du courant.

    Attributes:
        tension: Tension de la pile, en volts.
        intensite: Intensité du courant, en ampères.
        distances: Distance parcourue par chaque charge sur la boucle.
    """

    def __init__(self) -> None:
        """Crée l'interface, connecte les signaux et affiche l'état initial."""
        super().__init__()
        self.setObjectName("fenetre_circuit")
        self.setWindowTitle("Circuit en série")
        self.tension = TENSION_INITIALE
        self.intensite = 0.0

        # Charges réparties régulièrement sur la boucle : la charge numéro i
        # part de i x PERIMETRE / NB_CHARGES (0, 140, 280, ..., 1540)
        self.distances = [i * PERIMETRE / NB_CHARGES
                          for i in range(NB_CHARGES)]

        self._creer_interface()
        self._connecter_signaux()
        self._adapter_a_l_ecran()

        self.scene.afficher_tension(self.tension)
        self._mettre_a_jour()

    def _creer_interface(self) -> None:
        """Crée la scène, la vue, la zone des résultats, le diagramme et la minuterie."""
        disposition = QVBoxLayout(self)

        self.scene = SceneCircuit()
        self.vue = VueCircuit(self.scene)
        disposition.addWidget(self.vue, stretch=1)

        disposition_bas = QHBoxLayout()
        disposition.addLayout(disposition_bas)

        self.boite_resultats = QGroupBox("Résultats")
        self.boite_resultats.setObjectName("boite_resultats")
        disposition_resultats = QVBoxLayout(self.boite_resultats)
        self.etiquette_resultats = QLabel()
        self.etiquette_resultats.setObjectName("etiquette_resultats")
        disposition_resultats.addWidget(self.etiquette_resultats)
        disposition_bas.addWidget(self.boite_resultats, stretch=1)

        self._creer_diagramme()
        disposition_bas.addWidget(self.diagramme, stretch=2)

        self.minuterie = QTimer(self)
        self.minuterie.setInterval(INTERVALLE_MS)

    def _creer_diagramme(self) -> None:
        """Crée le diagramme à barres pyqtgraph des tensions.

        Titre, étiquette de l'axe vertical, plages fixes, axes noirs, graduations
        R1, R2, R3, interaction souris désactivée, puis self.barres : un
        BarGraphItem de trois barres de hauteur nulle, ajouté au diagramme.
        """
        self.diagramme = pg.PlotWidget()
        self.diagramme.setObjectName("diagramme_tensions")
        self.diagramme.setBackground("w")
        self.diagramme.setFixedHeight(HAUTEUR_DIAGRAMME)
        self.diagramme.setFocusPolicy(Qt.FocusPolicy.NoFocus)   # Tab reste dans la vue
        self.diagramme.setTitle("Tension aux bornes de chaque résistance",
                                color="k")
        self.diagramme.setLabel("left", "Tension (V)", color="black")
        # Plage verticale fixe : les barres restent comparables quand la
        # tension de la pile change. Plage horizontale : de 1 - 0,6 = 0,4
        # à 3 + 0,6 = 3,6, pour laisser une marge autour des barres.
        self.diagramme.setYRange(0, TENSION_MAX, padding=0)
        self.diagramme.setXRange(POSITIONS_BARRES[0] - LARGEUR_BARRE,
                                 POSITIONS_BARRES[-1] + LARGEUR_BARRE,
                                 padding=0)
        self.diagramme.setMouseEnabled(x=False, y=False)
        self._configurer_axes()
        self.barres = pg.BarGraphItem(
            x=POSITIONS_BARRES, height=[0] * len(POSITIONS_BARRES),
            width=LARGEUR_BARRE, brush="#f2d7a0", pen="k")
        self.diagramme.addItem(self.barres)

    def _configurer_axes(self) -> None:
        """Met les axes en noir et affiche R1, R2, R3 sous les barres.

        Author: Hakim
        """
        for nom_axe in ("left", "bottom"):
            axe = self.diagramme.getAxis(nom_axe)
            axe.setPen("k")
            axe.setTextPen("k")
        # Un seul niveau de graduations : une liste de couples
        # (position, texte)
        graduations = [(position, f"R{position}")
                       for position in POSITIONS_BARRES]
        self.diagramme.getAxis("bottom").setTicks([graduations])

    def _connecter_signaux(self) -> None:
        """Connecte chaque signal de la vue à la méthode de la fenêtre qui le traite.

        Connecte aussi le signal timeout de la minuterie à _avancer_charges.
        """
        self.vue.resistance_relachee.connect(self._traiter_relachement)
        self.vue.valeur_a_changer.connect(self._changer_valeur)
        self.vue.resistance_a_retirer.connect(self._retirer_resistance)
        self.vue.tension_a_changer.connect(self._changer_tension)
        self.vue.selection_a_deplacer.connect(self._selectionner_voisine)
        self.minuterie.timeout.connect(self._avancer_charges)

    def _adapter_a_l_ecran(self) -> None:
        """Dimensionne la fenêtre selon l'écran et la centre."""
        ecran = self.screen().availableGeometry()
        self.resize(ecran.width() // 2, ecran.height() * 2 // 3)
        cadre = self.frameGeometry()
        cadre.moveCenter(ecran.center())
        self.move(cadre.topLeft())

    def ajuster_vue(self) -> None:
        """Ajuste la vue pour que toute la scène soit visible."""
        self.vue.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event) -> None:
        """Réajuste la vue à chaque redimensionnement de la fenêtre.

        Args:
            event: L'événement de redimensionnement.
        """
        super().resizeEvent(event)
        self.ajuster_vue()

    # --- Souris et aimantation -------------------------------------------

    def _traiter_relachement(self) -> None:
        """Aimante la résistance relâchée sur un emplacement libre, sinon la renvoie.

        La résistance relâchée est la résistance sélectionnée. Son ancien
        emplacement est libéré avant la recherche ; si l'emplacement trouvé
        est occupé, ou si aucun n'est trouvé, elle retourne dans la réserve.
        Tout est ensuite mis à jour.
        """
        resistance = self.scene.resistance_selectionnee()
        # Clic dans une zone vide : aucune résistance sélectionnée,
        # rien ne bouge
        if resistance is not None:
            # L'ancien emplacement est libéré d'abord : un simple clic sur une
            # résistance placée la retrouve libre et la remet à la même place
            resistance.liberer_emplacement()
            emplacement = self.scene.emplacement_proche(resistance)
            if emplacement is not None and emplacement.est_libre():
                resistance.placer_dans(emplacement)
            else:
                resistance.retourner_reserve()
        self._mettre_a_jour()

    # --- Clavier -----------------------------------------------------------

    def _changer_valeur(self, sens: int) -> None:
        """Change la valeur de la résistance sélectionnée, puis met tout à jour.

        Args:
            sens: Le sens, 1 ou -1.
        """
        resistance = self.scene.resistance_selectionnee()
        if resistance is not None:
            resistance.changer_valeur(sens)
            self._mettre_a_jour()

    def _retirer_resistance(self) -> None:
        """Renvoie la résistance sélectionnée dans la réserve, puis met tout à jour."""
        resistance = self.scene.resistance_selectionnee()
        if resistance is not None:
            resistance.retourner_reserve()
            self._mettre_a_jour()

    def _selectionner_voisine(self, sens: int) -> None:
        """Sélectionne la résistance placée suivante.

        Les résistances placées sont parcourues dans l'ordre R1, R2, R3, en
        revenant au début après la dernière. Si aucune résistance placée n'est
        sélectionnée, la première est sélectionnée. Sans résistance placée,
        rien ne change.

        Args:
            sens: Le sens, toujours 1 (émis par Tab).
        """
        placees = [emplacement.occupant
                   for emplacement in self.scene.emplacements
                   if not emplacement.est_libre()]
        if not placees:
            return
        selection = self.scene.resistance_selectionnee()
        if selection in placees:
            # Le modulo fait le tour : après la dernière vient la première
            indice = (placees.index(selection) + sens) % len(placees)
        else:
            indice = 0
        # Une seule résistance sélectionnée à la fois
        self.scene.clearSelection()
        placees[indice].setSelected(True)

    def _changer_tension(self, sens: int) -> None:
        """Change la tension de la pile d'un pas, dans sa plage, puis met tout à jour.

        La nouvelle tension est affichée à côté de la pile.

        Args:
            sens: Le sens, 1 (augmenter) ou -1 (diminuer).
        """
        # round() évite les valeurs comme 9.499999999 avant de comparer
        # aux bornes ; un appui qui sortirait de la plage est ignoré
        nouvelle_tension = round(self.tension + sens * PAS_TENSION, 1)
        if TENSION_MIN <= nouvelle_tension <= TENSION_MAX:
            self.tension = nouvelle_tension
            self.scene.afficher_tension(self.tension)
            self._mettre_a_jour()

    # --- Physique ----------------------------------------------------------

    def _calculer(self, resistances: list) -> tuple:
        """Applique la loi d'Ohm en série, sans toucher à l'interface.

        Args:
            resistances: La liste des trois résistances (ohms).

        Returns:
            Un tuple (résistance totale en ohms, intensité en A, liste des
            trois tensions aux bornes en V).
        """
        # En série, le même courant traverse toutes les résistances
        resistance_totale = sum(resistances)
        intensite = self.tension / resistance_totale
        tensions = [resistance * intensite for resistance in resistances]
        return resistance_totale, intensite, tensions

    def _mettre_a_jour(self) -> None:
        """Met à jour les résultats, le diagramme et l'animation.

        Circuit ouvert : « Circuit ouvert », barres à zéro, charges cachées,
        minuterie arrêtée. Circuit fermé : résultats au format imposé (avec la
        ligne de la loi des mailles), hauteurs des barres, charges visibles et
        placées, minuterie démarrée.
        """
        ferme = self.scene.est_ferme()
        if ferme:
            resistances = self.scene.resistances_placees()
            resultats = self._calculer(resistances)
            resistance_totale, self.intensite, tensions = resultats
            texte = self._formater_resultats(resistances, resistance_totale,
                                             tensions)
            self.etiquette_resultats.setText(texte)
            self.barres.setOpts(height=tensions)
            self._placer_charges()
            if not self.minuterie.isActive():
                self.minuterie.start()
        else:
            self.intensite = 0.0
            self.etiquette_resultats.setText("Circuit ouvert")
            self.barres.setOpts(height=[0] * len(POSITIONS_BARRES))
            self.minuterie.stop()
        for charge in self.scene.charges:
            charge.setVisible(ferme)

    def _formater_resultats(self, resistances: list, resistance_totale: float,
                            tensions: list) -> str:
        """Construit le texte des résultats au format imposé.

        Args:
            resistances: Les trois résistances placées (ohms), de R1 à R3.
            resistance_totale: La résistance totale (ohms).
            tensions: Les trois tensions aux bornes (V), de U1 à U3.

        Returns:
            Le texte des résultats, une grandeur par ligne.

        Author: Hakim
        """
        lignes = [
            f"R totale = {resistance_totale:.0f} Ω",
            # L'intensité est en ampères : x 1000 pour l'afficher en mA
            f"I = {self.intensite * 1000:.2f} mA",
        ]
        paires = zip(resistances, tensions)
        for numero, (resistance, tension) in enumerate(paires, 1):
            lignes.append(f"U{numero} = {tension:.2f} V "
                          f"(R{numero} = {resistance} Ω)")
        # Loi des mailles : on additionne les tensions NON arrondies.
        # Additionner les valeurs affichées donnerait 8.99 V avec 10, 10 et
        # 22 Ω (2.14 + 2.14 + 4.71).
        lignes.append(f"U1 + U2 + U3 = {sum(tensions):.2f} V")
        return "\n".join(lignes)

    # --- Animation ---------------------------------------------------------

    def _position_sur_boucle(self, distance: float) -> QPointF:
        """Convertit une distance parcourue en point de la boucle.

        La distance est mesurée depuis le coin supérieur gauche de la boucle,
        dans le sens des aiguilles d'une montre (sens conventionnel du courant).

        Args:
            distance: La distance parcourue.

        Returns:
            Le point correspondant sur la boucle.
        """
        largeur = DROITE - GAUCHE   # fils du haut et du bas (600)
        hauteur = BAS - HAUT        # fils de droite et de gauche (240)
        # Le modulo retire les tours complets : 1700 donne le même point que 20
        reste = distance % PERIMETRE
        # On retranche la longueur de chaque segment parcouru en entier,
        # jusqu'à trouver le segment où se trouve la charge
        if reste < largeur:      # segment 1 : fil du haut, vers la droite
            return QPointF(GAUCHE + reste, HAUT)
        reste -= largeur
        if reste < hauteur:      # segment 2 : fil de droite, vers le bas
            return QPointF(DROITE, HAUT + reste)
        reste -= hauteur
        if reste < largeur:      # segment 3 : fil du bas, vers la gauche
            return QPointF(DROITE - reste, BAS)
        reste -= largeur
        # Segment 4 : fil de gauche, vers le haut
        return QPointF(GAUCHE, BAS - reste)

    def _placer_charges(self) -> None:
        """Place chaque charge selon la distance qu'elle a parcourue."""
        # Les charges sont centrées sur leur origine :
        # setPos() place directement leur centre
        for charge, distance in zip(self.scene.charges, self.distances):
            charge.setPos(self._position_sur_boucle(distance))

    def _avancer_charges(self) -> None:
        """Avance toutes les charges d'un pas proportionnel à l'intensité, plafonné.

        Appelée à chaque tic de la minuterie.
        """
        # Vitesse proportionnelle à l'intensité, plafonnée pour que les charges
        # ne « sautent » pas quand l'intensité est très grande
        pas = min(FACTEUR_VITESSE * self.intensite, VITESSE_MAX)
        for indice in range(len(self.distances)):
            self.distances[indice] += pas
        self._placer_charges()


def main() -> None:
    """Lance l'application."""
    app = QApplication(sys.argv)
    fenetre = FenetreCircuit()
    fenetre.show()
    fenetre.ajuster_vue()
    fenetre.vue.setFocus()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
