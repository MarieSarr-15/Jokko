"""WebSocket consumers — chat et jeux synchronisés."""
import json
import time
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from . import presence


class ChatConsumer(AsyncWebsocketConsumer):
    """Temps réel pour une discussion et ses jeux."""

    async def connect(self):
        self.discussion_id = self.scope['url_route']['kwargs']['discussion_id']
        self.room_group = f'chat_{self.discussion_id}'
        self.user = self.scope.get('user')
        self.guest_id = (self.scope.get('session') or {}).get('guest_id', '')
        self.accepte = False
        etat = await self.etat_discussion()
        if etat != 'active':
            if etat:   # l'autre est parti pendant une coupure : la page doit le savoir
                await self.accept()
                await self.envoyer('systeme', event='quitte')
            await self.close()
            return
        self.accepte = True
        self.regarde = False
        self.moi = self.identite()['user_id']
        if self.ami:
            presence.ouvrir(self.discussion_id, self.moi)

        await self.channel_layer.group_add(self.room_group, self.channel_name)
        await self.accept()
        await self.annoncer('online')
        if self.ami and presence.ouverte(self.discussion_id, self.autre_id):
            await self.envoyer('presence', event='online', guest_id='', user_id=self.autre_id)
        for message in await self.messages_manques(self.demande('depuis')):
            await self.envoyer('message', **message)
        vue = await self.vue_ouverte(self.demande('partie'))
        if vue:
            await self.envoyer('jeu', vue=vue)
        await self.ami_event(None)   # demande ou réponse arrivée pendant une coupure
        await self.envoyer('pret')

    async def disconnect(self, close_code):
        if not getattr(self, 'accepte', False):
            return
        await self.channel_layer.group_discard(self.room_group, self.channel_name)
        if self.ami:
            self.regarder(False)
            presence.ouvrir(self.discussion_id, self.moi, False)
            if presence.ouverte(self.discussion_id, self.moi):   # encore ouverte dans un autre onglet
                return
        await self.annoncer('offline')

    def regarder(self, oui):
        if self.regarde != oui:
            self.regarde = oui
            presence.regarder(self.discussion_id, self.moi, oui)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or '{}')
        except json.JSONDecodeError:
            return
        if not isinstance(data, dict):
            return
        action = data.get('action')

        if action == 'ping':
            await self.envoyer('pong')
        elif action == 'regarde':
            if self.ami:
                self.regarder(data.get('oui') is True)
                if self.regarde:
                    await self.tout_lu()
        elif action == 'message':
            contenu = str(data.get('contenu') or '').strip()
            if not contenu or len(contenu) > 2000:
                return
            msg = await self.creer_message(contenu, str(data.get('cle') or '')[:40])
            if msg == 'bloque':
                await self.envoyer('jeu_refus', message='Tu es bloqué : tu ne peux plus écrire.')
            elif msg:
                await self.channel_layer.group_send(
                    self.room_group, {'type': 'chat_message', 'message': msg})
        elif action == 'cadeau':
            # Un cadeau à la fois : l'animation a le temps de se jouer
            if time.monotonic() - getattr(self, 'dernier_cadeau', -10) < 1.5:
                return
            msg, refus = await self.offrir(data.get('cadeau'))
            if refus:
                await self.envoyer('cadeau_refus', message=refus)
            elif msg and msg != 'bloque':
                self.dernier_cadeau = time.monotonic()
                await self.channel_layer.group_send(
                    self.room_group, {'type': 'chat_message', 'message': msg})
        elif action == 'typing':
            await self.channel_layer.group_send(
                self.room_group, {'type': 'typing_event', **self.identite()})
        elif action in ('invite_jeu', 'repondre_jeu', 'coup', 'quitter_jeu'):
            partie_id, refus = await self.action_jeu(action, data)
            if refus:
                await self.envoyer('jeu_refus', **refus)
            elif partie_id:
                await self.channel_layer.group_send(
                    self.room_group, {'type': 'jeu_event', 'partie_id': partie_id})

    def demande(self, nom):
        """Nombre donné dans l'adresse par la page, None s'il manque."""
        valeur = parse_qs(self.scope.get('query_string', b'').decode()).get(nom, [''])[0]
        return int(valeur) if valeur.isdecimal() and len(valeur) < 19 else None

    # --- Envois ---

    def identite(self):
        connecte = self.user and self.user.is_authenticated
        return {'guest_id': self.guest_id, 'user_id': self.user.id if connecte else None}

    async def annoncer(self, event):
        await self.channel_layer.group_send(
            self.room_group, {'type': 'presence_event', 'event': event, **self.identite()})

    async def envoyer(self, genre, **donnees):
        await self.send(text_data=json.dumps({**donnees, 'type': genre}))

    async def chat_message(self, event):
        if self.ami and self.regarde and event['message']['auteur_user_id'] != self.moi:
            await self.tout_lu()
        await self.envoyer('message', **event['message'])

    async def ami_event(self, event):
        vue = await self.vue_ami()
        if vue:
            await self.envoyer('ami', **vue)

    async def presence_event(self, event):
        await self.envoyer('presence', **{k: v for k, v in event.items() if k != 'type'})

    async def typing_event(self, event):
        await self.envoyer('typing', **{k: v for k, v in event.items() if k != 'type'})

    async def system_event(self, event):
        await self.envoyer('systeme', event=event['event'])

    async def compte_event(self, event):
        if event['guest_id'] == self.guest_id and not (self.user and self.user.is_authenticated):
            await self.envoyer('recharger')

    async def jeu_event(self, event):
        # Chaque joueur calcule sa propre vue : les réponses de l'autre restent cachées
        vue = await self.vue_partie(event['partie_id'])
        if vue:
            await self.envoyer('jeu', vue=vue)

    # --- Base de données ---

    @database_sync_to_async
    def etat_discussion(self):
        """Statut de la discussion, None pour un étranger."""
        from .models import Discussion
        d = Discussion.objects.filter(pk=self.discussion_id).first()
        if not d or not d.est_participant(user=self.user, guest_id=self.guest_id):
            return None
        self.ami = d.type_match == 'ami'
        if self.ami:
            self.autre_id = d.participant2_user_id if d.participant1_user_id == self.user.id else d.participant1_user_id
        return d.statut

    @database_sync_to_async
    def vue_ami(self):
        from amis.services import lien

        from .models import Discussion
        d = Discussion.objects.filter(pk=self.discussion_id).first()
        return lien(d, self.user, self.guest_id) if d else None

    @database_sync_to_async
    def tout_lu(self):
        from amis.services import marquer_vu
        from games.services import role_dans

        from .models import Discussion
        d = Discussion.objects.filter(pk=self.discussion_id).first()
        role = role_dans(d, self.user, '') if d else None
        if role:
            marquer_vu(d.pk, role)

    @database_sync_to_async
    def messages_manques(self, depuis):
        """Messages arrivés pendant une coupure, après le dernier affiché."""
        from .models import Message
        from .services import message_json
        if depuis is None:
            return []
        return [message_json(m) for m in Message.objects.filter(
            discussion_id=self.discussion_id, pk__gt=depuis, est_supprime=False).exclude(type='systeme')[:500]]

    @database_sync_to_async
    def offrir(self, code):
        """Retourne (message, refus éventuel)."""
        from . import cadeaux
        if not isinstance(code, str) or code not in cadeaux.CADEAUX:
            return None, None
        abonne = self.user and self.user.is_authenticated and self.user.est_premium
        if cadeaux.CADEAUX[code][2] and not abonne:
            return None, 'Ce cadeau est réservé aux abonnés.'
        return self._enregistrer(cadeaux.tirer(code), 'cadeau'), None

    @database_sync_to_async
    def creer_message(self, contenu, cle=''):
        return self._enregistrer(contenu, 'texte', cle)

    def _enregistrer(self, contenu, genre, cle=''):
        from amis import notifs
        from moderation.services import ecarte

        from .models import Discussion, Message
        from .services import message_json
        # Plus aucun message une fois la discussion quittée
        discussion = Discussion.objects.filter(pk=self.discussion_id, statut='active').first()
        if not discussion:
            return None
        user = self.user if self.user and self.user.is_authenticated else None
        if user:
            user.refresh_from_db(fields=['is_suspended', 'suspension_until'])
        if ecarte(user, self.guest_id):
            return 'bloque'
        qui = {'discussion_id': self.discussion_id, 'auteur_user': user,
               'auteur_guest': '' if user else self.guest_id}
        deja = Message.objects.filter(**qui, cle=cle).first() if cle else None
        msg = deja or Message.objects.create(**qui, contenu=contenu, type=genre, cle=cle)
        if not deja and discussion.type_match == 'ami':
            notifs.nouveau_message(discussion, user)
        return message_json(msg)

    @database_sync_to_async
    def action_jeu(self, action, data):
        """Retourne (identifiant de la partie modifiée, refus éventuel)."""
        from games import services

        from .models import Discussion
        discussion = Discussion.objects.get(pk=self.discussion_id)
        qui = (discussion, self.user, self.guest_id)
        try:
            if action == 'invite_jeu':
                partie = services.lancer(*qui, data.get('jeu_id'))
            elif action == 'repondre_jeu':
                partie = services.repondre(*qui, data.get('partie_id'), data.get('accepter') is True)
            elif action == 'coup':
                partie = services.jouer(*qui, data.get('partie_id'), data.get('coup'))
            else:
                partie = services.quitter(*qui, data.get('partie_id'))
        except services.JeuRefuse as refus:
            return None, {
                'message': refus.message, 'premium': refus.premium, 'connexion': refus.connexion}
        return (partie.pk if partie else None), None

    @database_sync_to_async
    def vue_partie(self, partie_id):
        from games.models import Partie
        from games.services import vue_partie
        partie = (Partie.objects.select_related('jeu', 'discussion', 'lanceur_user')
                  .filter(pk=partie_id).first())
        return vue_partie(partie, self.user, self.guest_id) if partie else None

    @database_sync_to_async
    def vue_ouverte(self, partie_id=None):
        """Partie à afficher : celle en cours, ou celle qui s'est finie pendant une coupure."""
        from games.services import partie_ouverte, vue_partie

        from .models import Discussion
        discussion = Discussion.objects.get(pk=self.discussion_id)
        partie = partie_ouverte(discussion)
        if not partie and partie_id:
            partie = discussion.parties.select_related('jeu', 'lanceur_user').filter(pk=partie_id).first()
        return vue_partie(partie, self.user, self.guest_id) if partie else None
