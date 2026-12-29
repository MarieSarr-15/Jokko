"""Parties : lancement, limites, choix des questions et enregistrement."""
import random

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import annonces, moteur
from .models import Jeu, Partie, PartieSolo, QuestionJeu

NB_QUESTIONS = 10


class JeuRefuse(Exception):
    """Jeu refusé. `premium` ou `connexion` disent ce qui lèverait le blocage."""

    def __init__(self, message, premium=False, connexion=False):
        super().__init__(message)
        self.message, self.premium, self.connexion = message, premium, connexion


def _connecte(user):
    return user if user and user.is_authenticated and not user.is_guest else None


def _exiger_compte(user):
    if not _connecte(user):
        raise JeuRefuse('Connecte-toi pour jouer.', connexion=True)


def _est_premium(user):
    return bool(_connecte(user) and user.est_premium)


def role_dans(discussion, user, guest_id):
    """'1' ou '2' selon la place dans la discussion, None si étranger."""
    user = _connecte(user)
    if user:
        if discussion.participant1_user_id == user.id:
            return '1'
        return '2' if discussion.participant2_user_id == user.id else None
    if guest_id and discussion.participant1_guest == guest_id:
        return '1'
    return '2' if guest_id and discussion.participant2_guest == guest_id else None


def parties_restantes(user):
    """Essais qui restent aujourd'hui, tous jeux ensemble. None = sans limite."""
    if _est_premium(user):
        return None
    if not _connecte(user):
        return settings.PARTIES_GRATUITES_JOUR
    jour = timezone.localdate()
    # À deux, une partie acceptée compte pour les deux joueurs ; refusée, pour personne
    jouees = (Partie.objects.filter(
        Q(discussion__participant1_user=user.pk) | Q(discussion__participant2_user=user.pk),
        statut__in=('en_cours', 'terminee'), cree_le__date=jour).count()
              + PartieSolo.objects.filter(joueur_user=user.pk, cree_le__date=jour).count())
    return max(0, settings.PARTIES_GRATUITES_JOUR - jouees)


def _essais_finis():
    return (f'Tu as déjà joué {settings.PARTIES_GRATUITES_JOUR} fois aujourd’hui. Reviens demain, ou prends Premium, '
            f'à partir de {settings.PREMIUM_OFFRES["jour"]["prix"]} FCFA, pour jouer sans limite.')


def _verifier_limite(user):
    if parties_restantes(user) == 0:
        raise JeuRefuse(_essais_finis(), premium=True)


def _role_epuise(discussion):
    """Rôle du premier joueur qui n'a plus d'essai, sinon None."""
    joueurs = {'1': discussion.participant1_user, '2': discussion.participant2_user}
    return next((role for role, user in joueurs.items() if parties_restantes(user) == 0), None)


# --- Choix des questions ---

def _deja_vues(parties):
    """Identifiants déjà posés, du plus récent au plus ancien."""
    vues = {}
    for donnees in parties.order_by('-id').values_list('donnees', flat=True)[:80]:
        for qid in (donnees or {}).get('question_ids', []):
            vues.setdefault(qid, None)
    return list(vues)


def _tirer(jeu, vues, genre=None):
    questions = QuestionJeu.objects.filter(jeu=jeu, est_actif=True)
    if genre:
        questions = questions.filter(type_question=genre)
    ids = set(questions.values_list('id', flat=True))
    neuves = list(ids - set(vues))
    random.shuffle(neuves)
    # Réserve épuisée : on reprend les plus anciennes d'abord
    anciennes = [i for i in reversed(vues) if i in ids]
    choisies = (neuves + anciennes)[:NB_QUESTIONS]
    if len(choisies) < NB_QUESTIONS:
        raise JeuRefuse('Ce jeu n’a pas encore assez de questions.')
    random.shuffle(choisies)
    par_id = questions.in_bulk(choisies)
    return [par_id[i] for i in choisies]


def _item(question):
    options = [str(o) for o in question.options]
    if question.type_question == 'choix' and question.bonne_reponse:
        random.shuffle(options)
    item = {'texte': question.texte, 'options': options}
    if question.bonne_reponse:
        item.update(bonne=options.index(question.bonne_reponse), explication=question.explication)
    return item


def _donnees(jeu, joueurs, parties, niveau=None):
    """État de départ complet d'une partie."""
    items, ids = None, []
    if jeu.moteur == 'calcul':
        items = moteur.generer_calculs(NB_QUESTIONS)
    elif jeu.moteur == 'aov':
        vues, items = _deja_vues(parties), {}
        for genre in ('action', 'verite'):
            tirage = _tirer(jeu, vues, genre)
            items[genre] = [q.texte for q in tirage]
            ids += [q.id for q in tirage]
    elif jeu.moteur in moteur.A_QUESTIONS:
        tirage = _tirer(jeu, _deja_vues(parties))
        items, ids = [_item(q) for q in tirage], [q.id for q in tirage]
    d = moteur.nouvelle(jeu.moteur, joueurs, items, niveau, random.choice(joueurs))
    d['question_ids'] = ids
    annonces.poser(d)
    return d


# --- Jeux à deux ---

def _parties_des_joueurs(discussion, jeu):
    q = Q(discussion=discussion)
    for user_id in (discussion.participant1_user_id, discussion.participant2_user_id):
        if user_id:
            q |= Q(discussion__participant1_user=user_id) | Q(discussion__participant2_user=user_id)
    for guest in (discussion.participant1_guest, discussion.participant2_guest):
        if guest:
            q |= Q(discussion__participant1_guest=guest) | Q(discussion__participant2_guest=guest)
    return Partie.objects.filter(q, jeu=jeu)


def _role_lanceur(partie):
    return role_dans(partie.discussion, partie.lanceur_user, partie.lanceur_guest)


def lancer(discussion, user, guest_id, jeu_id):
    """Crée une invitation. Lève JeuRefuse si ce n'est pas permis."""
    if discussion.statut != 'active' or not role_dans(discussion, user, guest_id):
        raise JeuRefuse('Cette discussion est terminée.')
    _exiger_compte(user)
    try:
        jeu = Jeu.objects.exclude(moteur='').get(pk=jeu_id, est_actif=True, mode='duo')
    except (Jeu.DoesNotExist, ValueError, TypeError):
        raise JeuRefuse('Ce jeu est indisponible.') from None
    if discussion.parties.filter(statut='en_cours').exists():
        raise JeuRefuse('Une partie est déjà en cours. Terminez-la ou quittez-la d’abord.')

    if jeu.is_premium and not _est_premium(user):
        raise JeuRefuse(f'« {jeu.nom} » se lance avec Premium.', premium=True)
    _verifier_limite(user)
    discussion.parties.filter(statut='invitation').update(statut='refusee')
    # L'autre n'a plus d'essai : la partie ne s'ouvre pas, et chacun est prévenu
    epuise = _role_epuise(discussion)
    return Partie.objects.create(
        discussion=discussion, jeu=jeu, lanceur_user_id=user.pk,
        statut='refusee' if epuise else 'invitation', donnees={'epuise': epuise} if epuise else {})


def _partie(partie_id, discussion):
    try:
        return (Partie.objects.select_for_update(of=('self',))
                .select_related('jeu', 'discussion', 'lanceur_user')
                .get(pk=partie_id, discussion=discussion))
    except (Partie.DoesNotExist, ValueError, TypeError):
        return None


@transaction.atomic
def repondre(discussion, user, guest_id, partie_id, accepter):
    """L'invité (jamais le lanceur) accepte ou refuse. Retourne la partie ou None."""
    partie, role = _partie(partie_id, discussion), role_dans(discussion, user, guest_id)
    if (not partie or not role or partie.statut != 'invitation'
            or discussion.statut != 'active' or role == _role_lanceur(partie)):
        return None
    if accepter:
        _exiger_compte(user)
        epuise = _role_epuise(discussion)   # un essai a pu être joué ailleurs depuis l'invitation
        if epuise:
            partie.donnees, partie.statut = {'epuise': epuise}, 'refusee'
        else:
            partie.donnees = _donnees(
                partie.jeu, ['1', '2'], _parties_des_joueurs(discussion, partie.jeu))
            partie.statut = 'en_cours'
    else:
        partie.statut = 'refusee'
    partie.save(update_fields=['donnees', 'statut'])
    return partie


@transaction.atomic
def jouer(discussion, user, guest_id, partie_id, coup):
    partie, role = _partie(partie_id, discussion), role_dans(discussion, user, guest_id)
    if not partie or not role or partie.statut != 'en_cours':
        return None
    if not moteur.jouer(partie.donnees, role, coup):
        return None
    if partie.donnees['phase'] == 'fini':
        partie.statut, partie.terminee_le = 'terminee', timezone.now()
        partie.score_p1 = partie.donnees['score']['1']
        partie.score_p2 = partie.donnees['score']['2']
    partie.save()
    return partie


@transaction.atomic
def quitter(discussion, user, guest_id, partie_id):
    """Arrête une partie ou retire une invitation."""
    partie, role = _partie(partie_id, discussion), role_dans(discussion, user, guest_id)
    if (not partie or not role
            or partie.statut not in ('invitation', 'en_cours')):
        return None
    if partie.statut == 'invitation':
        partie.statut = 'refusee'
    else:
        partie.statut, partie.terminee_le = 'terminee', timezone.now()
        partie.donnees['abandon'] = role
    partie.save()
    return partie


def vue_partie(partie, user, guest_id):
    """Ce que ce joueur doit afficher."""
    role = role_dans(partie.discussion, user, guest_id)
    if not role:
        return None
    v = {
        'id': partie.id, 'statut': partie.statut,
        'jeu': {'id': partie.jeu_id, 'nom': partie.jeu.nom, 'icone': partie.jeu.icone},
        'lanceur': role == _role_lanceur(partie),
        'abandon': bool(partie.donnees.get('abandon')),
        'jai_quitte': partie.donnees.get('abandon') == role,
        'restantes': parties_restantes(user) if partie.statut == 'terminee' else None,
    }
    if partie.donnees.get('epuise'):
        v['epuise'] = 'moi' if partie.donnees['epuise'] == role else 'autre'
        v['message'] = (_essais_finis() if v['epuise'] == 'moi' else
                        'L’inconnu ne peut plus jouer aujourd’hui. Vous pouvez continuer à discuter.')
    if partie.statut in ('en_cours', 'terminee') and not v['abandon']:
        v['etat'] = moteur.vue(partie.donnees, role)
    return v


def partie_ouverte(discussion):
    """Partie ou invitation à réafficher après un rechargement de page."""
    return (discussion.parties.filter(statut__in=('invitation', 'en_cours'), )
            .exclude(jeu__moteur='').order_by('-id').first())


# --- Jeux seuls ---

def _identite_solo(user, guest_id):
    membre = _connecte(user)
    return {'joueur_user': membre} if membre else {'joueur_user': None, 'joueur_guest': guest_id}


def parties_solo(user, guest_id):
    return PartieSolo.objects.filter(**_identite_solo(user, guest_id))


def commencer_solo(jeu, user, guest_id, niveau='facile'):
    """Commence une nouvelle partie. Une partie quittée est perdue : on repart de zéro."""
    _exiger_compte(user)
    miennes = parties_solo(user, guest_id).filter(jeu=jeu)
    du_jour = miennes.filter(cree_le__date=timezone.localdate())
    en_cours = du_jour.filter(statut='en_cours').first()
    if en_cours and not en_cours.donnees.get('annonce'):   # déjà commencée, puis quittée
        en_cours = None
    # Essais finis : même une partie quittée ne se rouvre pas (sauf double clic sur « Jouer »)
    if not en_cours or timezone.now() - en_cours.cree_le > timezone.timedelta(seconds=10):
        _verifier_limite(user)
    if en_cours and (jeu.moteur not in ('memory', 'mots') or en_cours.donnees.get('niveau') == niveau):
        return en_cours
    _verifier_limite(user)
    if niveau not in moteur.NIVEAUX:
        niveau = 'facile'
    miennes.filter(statut='en_cours').update(statut='terminee', terminee_le=timezone.now())
    return PartieSolo.objects.create(
        jeu=jeu, donnees=_donnees(jeu, ['1'], miennes, niveau), **_identite_solo(user, guest_id))


@transaction.atomic
def jouer_solo(partie_id, user, guest_id, coup):
    partie = (parties_solo(user, guest_id).select_for_update(of=('self',))
              .filter(pk=partie_id).first())
    if not partie:
        return None
    if partie.statut == 'en_cours' and moteur.jouer(partie.donnees, '1', coup):
        partie.score = partie.donnees['score']['1']
        if partie.donnees['phase'] == 'fini':
            partie.statut, partie.terminee_le = 'terminee', timezone.now()
        partie.save()
    return partie
