"""Tables de la base. Toutes les dates sont des secondes UTC (epoch)."""
from sqlalchemy import JSON, ForeignKey, Index, UniqueConstraint, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Point(Base):
    __tablename__ = "points"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(unique=True)
    nom: Mapped[str]
    emplacement: Mapped[str] = mapped_column(default="")
    lat: Mapped[float]
    lon: Mapped[float]
    seuil_dechets: Mapped[float] = mapped_column(default=80)  # %
    seuil_eau: Mapped[float] = mapped_column(default=40)  # cm
    intervalle_s: Mapped[int] = mapped_column(default=600)  # délai prévu entre deux envois
    cle_hash: Mapped[str] = mapped_column(unique=True)
    actif: Mapped[bool] = mapped_column(default=True)
    cree_le: Mapped[float]
    dernier_contact_le: Mapped[float | None]  # dernier message reçu, même invalide


class Mesure(Base):
    __tablename__ = "mesures"
    __table_args__ = (
        UniqueConstraint("point_id", "mesure_id"),  # un renvoi ne crée pas de doublon
        Index("ix_mesures_recentes", "point_id", "valide", "mesure_le"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id"))
    mesure_id: Mapped[str | None]
    remplissage: Mapped[float | None]
    eau: Mapped[float | None]
    valide: Mapped[bool]
    mesure_le: Mapped[float]
    recu_le: Mapped[float]


class Alerte(Base):
    __tablename__ = "alertes"
    __table_args__ = (
        # Une seule alerte ouverte par point et par type : pas de répétition.
        Index(
            "ux_alerte_ouverte", "point_id", "type", unique=True,
            sqlite_where=text("resolue_le IS NULL"),
            postgresql_where=text("resolue_le IS NULL"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id"))
    type: Mapped[str]  # panier | eau | muet
    ouverte_le: Mapped[float]
    resolue_le: Mapped[float | None]
    motif: Mapped[str | None]
    point: Mapped[Point] = relationship()


class Vidange(Base):
    __tablename__ = "vidanges"
    __table_args__ = (UniqueConstraint("point_id", "action_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id"), index=True)
    action_id: Mapped[str | None]
    declaree_le: Mapped[float]
    remplissage_avant: Mapped[float | None]
    eau_avant: Mapped[float | None]
    statut: Mapped[str] = mapped_column(default="en_attente")  # en_attente | confirmee | infirmee
    verifiee_le: Mapped[float | None]


class Depot(Base):
    """Point de départ des équipes (une seule ligne)."""
    __tablename__ = "depot"
    id: Mapped[int] = mapped_column(primary_key=True)
    lat: Mapped[float]
    lon: Mapped[float]


class Tournee(Base):
    """Une tournée démarrée. Son ordre est figé pour ne pas changer sous les yeux de l'agent."""
    __tablename__ = "tournees"
    id: Mapped[int] = mapped_column(primary_key=True)
    demarree_le: Mapped[float]
    terminee_le: Mapped[float | None]
    plan: Mapped[dict] = mapped_column(JSON)


class Connexion(Base):
    """Sessions ouvertes. En base, pour qu'un redémarrage ne déconnecte pas les agents."""
    __tablename__ = "connexions"
    jeton_hash: Mapped[str] = mapped_column(primary_key=True)
    role: Mapped[str]  # gestionnaire | agent
    expire_le: Mapped[float]


def creer_moteur(url: str):
    moteur = create_engine(url)
    if moteur.dialect.name == "sqlite":
        @event.listens_for(moteur, "connect")
        def _reglages(connexion, _):
            connexion.execute("PRAGMA journal_mode=WAL")
            connexion.execute("PRAGMA foreign_keys=ON")
            connexion.execute("PRAGMA busy_timeout=5000")
    Base.metadata.create_all(moteur)
    return moteur
