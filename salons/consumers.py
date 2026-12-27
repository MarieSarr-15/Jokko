"""Temps réel d'un salon."""
import json
import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from accounts.membres import Refus, exiger_membre, membre


class SalonConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        from . import services
        self.code = self.scope['url_route']['kwargs']['code']
        self.user = self.scope.get('user')
        self.entre = False
        if not await database_sync_to_async(services.peut_entrer)(self.code, self.user):
            await self.close()
            return
        self.moi = self.user.pk if membre(self.user) else None
        self.personne = self.moi or f"g{(self.scope.get('session') or {}).get('guest_id', self.channel_name)}"
        self.groupe, self.dernier = services.groupe(self.code), -10
        await self.channel_layer.group_add(self.groupe, self.channel_name)
        await self.accept()
        services.entrer(self.code, self.personne)
        self.entre = True
        messages = await database_sync_to_async(services.historique)(self.code)
        await self.envoyer('historique', messages=[self.pour_moi(m) for m in messages],
                           restants=await self.restants())
        await self.channel_layer.group_send(self.groupe, {'type': 'compte'})

    async def disconnect(self, close_code):
        from . import services
        if not getattr(self, 'entre', False):
            return
        services.sortir(self.code, self.personne)
        await self.channel_layer.group_discard(self.groupe, self.channel_name)
        await self.channel_layer.group_send(self.groupe, {'type': 'compte'})

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or '{}')
        except json.JSONDecodeError:
            return
        if not isinstance(data, dict):
            return
        try:
            if data.get('action') == 'ping':
                await self.envoyer('pong')
            elif data.get('action') == 'message':
                if time.monotonic() - self.dernier < 1:
                    raise Refus('Doucement ! Attends une seconde entre deux messages.')
                message = await self.ecrire(data.get('contenu'))
                self.dernier = time.monotonic()
                await self.channel_layer.group_send(self.groupe, {'type': 'nouveau', 'message': message})
                await self.envoyer('restants', restants=await self.restants())
            elif data.get('action') == 'signaler':
                await self.signaler(data.get('id'))
                await self.envoyer('info', message='Merci, le message a été signalé.')
        except Refus as refus:
            await self.envoyer('refus', message=refus.message, premium=refus.premium,
                               connexion=refus.connexion)

    # --- Envois ---

    async def envoyer(self, genre, **donnees):
        await self.send(text_data=json.dumps({**donnees, 'type': genre}))

    def pour_moi(self, message):
        propre = {k: v for k, v in message.items() if k != 'auteur_id'}
        return {**propre, 'moi': self.moi is not None and message['auteur_id'] == self.moi}

    async def nouveau(self, event):
        await self.envoyer('message', message=self.pour_moi(event['message']))

    async def compte(self, event):
        from . import services
        await self.envoyer('compte', nombre=services.nombre(self.code))

    async def efface(self, event):
        await self.envoyer('efface', id=event['id'])

    # --- Base de données ---

    @database_sync_to_async
    def restants(self):
        from . import services
        return services.restants(self.user)

    @database_sync_to_async
    def ecrire(self, contenu):
        from . import services
        return services.en_json(services.ecrire(self.code, self.user, contenu))

    @database_sync_to_async
    def signaler(self, message_id):
        from moderation.services import signaler_salon
        signaler_salon(exiger_membre(self.user), self.code, message_id)
