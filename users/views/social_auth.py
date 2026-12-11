"""Connexion via Google, Facebook et Apple."""
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
import jwt
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import id_token
from google.auth.transport import requests
from rest_framework.response import Response
from rest_framework import status
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings
from django.shortcuts import redirect
from django.http import JsonResponse
from allauth.socialaccount.providers.oauth2.views import OAuth2CallbackView
from allauth.socialaccount.providers.apple.views import AppleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Error
from ..models import *
from ..serializers import *
import logging
from allauth.socialaccount.models import SocialAccount
import requests
logger = logging.getLogger(__name__)


#@csrf_exempt
# users/views.py
# users/views.py - MODIFIEZ GoogleLoginView
# users/views.py - MODIFIEZ GoogleLoginView pour ajouter plus de logs
class GoogleLoginView(APIView):
    permission_classes = [AllowAny]
    
    # 🔥 Mot de passe par défaut pour les utilisateurs Google
    DEFAULT_GOOGLE_PASSWORD = "Demo@1234"
    logger.info(f"BACKEND GOOGLE_CLIENT_ID: {settings.GOOGLE_CLIENT_ID}")
    def post(self, request):
        # Accepter les deux types de tokens
        access_token = request.data.get("access_token")
        id_token_str = request.data.get("id_token")
        if id_token_str and isinstance(id_token_str, str):
            # Convert string to bytes
            id_token_bytes = id_token_str.encode('utf-8')
            decoded = jwt.decode(id_token_bytes, options={"verify_signature": False})
            print(decoded["aud"])
        elif id_token_str:
            decoded = jwt.decode(id_token_str, options={"verify_signature": False})
            print(decoded["aud"])
        logger.debug(f" Requête Google reçue: access_token={access_token is not None}, id_token={id_token_str is not None}")

        if not access_token and not id_token_str:
            return Response(
                {"error": "access_token ou id_token requis"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Traitement id_token (mobile)
        if id_token_str:
            logger.info("📱Traitement comme id_token (mobile)")
            try:
                id_info = id_token.verify_oauth2_token(
                    id_token_str, 
                    GoogleAuthRequest(),
                    settings.GOOGLE_CLIENT_ID,
                    clock_skew_in_seconds=60
                )
                
                email = id_info.get('email')
                if not email:
                    return Response(
                        {"error": "Email non fourni par Google"}, 
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                first_name = id_info.get('given_name', '')
                last_name = id_info.get('family_name', '')
                
                # 🔥 Vérifier si l'utilisateur existe déjà
                user = User.objects.filter(email=email).first()
                
                if user:
                    # Utilisateur existant - mettre à jour si nécessaire
                    logger.info(f"Utilisateur existant trouvé: {email}")
                    created = False
                else:
                    # 🔥 NOUVEL UTILISATEUR - Créer avec mot de passe par défaut
                    logger.info(f"Création nouvel utilisateur Google: {email}")
                    
                    base_username = email.split("@")[0]
                    username = base_username
                    counter = 1
                    
                    while User.objects.filter(username=username).exists():
                        username = f"{base_username}_{counter}"
                        counter += 1
                    
                    # 🔥 Créer l'utilisateur avec mot de passe par défaut
                    user = User.objects.create(
                        email=email,
                        username=username,
                        first_name=first_name,
                        last_name=last_name,
                        phone_full=None,
                        is_verified=True,
                        is_active=True,
                        auth_provider="google",
                        role='buyer',  # Rôle par défaut
                    )
                    
                    # 🔥 Définir le mot de passe par défaut (hashé)
                    user.set_password(self.DEFAULT_GOOGLE_PASSWORD)
                    user.save()
                    
                    created = True
                    
                    # Créer SocialAccount pour lier le compte Google
                    SocialAccount.objects.create(
                        user=user,
                        provider='google',
                        uid=id_info.get('sub'),
                        extra_data=id_info
                    )
                
                # Générer les tokens JWT
                refresh = RefreshToken.for_user(user)
                
                return Response({
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "user_id": user.id,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "is_new_user": created,
                    "role": user.role,
                    "is_seller": user.is_seller,
                    "message": "Connexion Google (mobile) réussie",
                    # 🔥 Retourner le mot de passe par défaut uniquement pour les nouveaux utilisateurs
                    "default_password": self.DEFAULT_GOOGLE_PASSWORD if created else None,
                })
                
            except ValueError as e:
                logger.error(f" id_token invalide: {str(e)}")
                return Response(
                    {"error": f"Token Google invalide: {str(e)}"},
                    status=status.HTTP_401_UNAUTHORIZED
                )
        
        # Traitement access_token (web)
        elif access_token:
            logger.info(" Traitement comme access_token (web)")
            
            google_response = requests.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10
            )

            if google_response.status_code != 200:
                logger.error(" Access token Google invalide: %s", google_response.text)
                return Response(
                    {"error": "Token Google invalide"},
                    status=status.HTTP_401_UNAUTHORIZED
                )

            userinfo = google_response.json()
            
            email = userinfo.get("email")
            if not email:
                return Response(
                    {"error": "Email non fourni par Google"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            first_name = userinfo.get("given_name", "")
            last_name = userinfo.get("family_name", "")
            google_id = userinfo.get("sub")
            
            # 🔥 Vérifier si l'utilisateur existe déjà
            user = User.objects.filter(email=email).first()
            
            if user:
                # Utilisateur existant
                logger.info(f"✅ Utilisateur existant trouvé: {email}")
                created = False
                
                # Mettre à jour les informations si nécessaire
                if not user.first_name and first_name:
                    user.first_name = first_name
                if not user.last_name and last_name:
                    user.last_name = last_name
                user.auth_provider = "google"
                user.is_verified = True
                user.is_active = True
                user.save()
                
            else:
                # 🔥 NOUVEL UTILISATEUR - Créer avec mot de passe par défaut
                logger.info(f" Création nouvel utilisateur Google: {email}")
                
                base_username = email.split("@")[0]
                username = base_username
                counter = 1
                
                while User.objects.filter(username=username).exists():
                    username = f"{base_username}_{counter}"
                    counter += 1
                
                # 🔥 Créer l'utilisateur
                user = User.objects.create(
                    email=email,
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    phone_full=None,
                    is_verified=True,
                    is_active=True,
                    auth_provider="google",
                    role='buyer',  # Rôle par défaut
                )
                
                # 🔥 Définir le mot de passe par défaut
                user.set_password(self.DEFAULT_GOOGLE_PASSWORD)
                user.save()
                
                created = True
                
                # Créer SocialAccount si on a l'ID Google
                if google_id:
                    SocialAccount.objects.create(
                        user=user,
                        provider='google',
                        uid=google_id,
                        extra_data=userinfo
                    )
            
            # 🔥 JWT local
            refresh = RefreshToken.for_user(user)

            return Response({
                "refresh": str(refresh),
                "access": str(refresh.access_token),
                "user_id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_new_user": created,
                "role": user.role,
                "is_seller": user.is_seller,
                "message": "Connexion Google réussie",
                # 🔥 Retourner le mot de passe par défaut uniquement pour les nouveaux utilisateurs
                "default_password": self.DEFAULT_GOOGLE_PASSWORD if created else None,
            })
        
        else:
            return Response(
                {"error": "Token Google requis"},
                status=status.HTTP_400_BAD_REQUEST
            )


@api_view(['GET'])
@permission_classes([AllowAny])
def google_config_debug(request):
    """Debug endpoint pour vérifier la configuration Google"""
    return Response({
        'google_client_id': settings.GOOGLE_CLIENT_ID,
        'google_client_id_exists': bool(settings.GOOGLE_CLIENT_ID),
        'allowed_hosts': settings.ALLOWED_HOSTS,
        'debug': settings.DEBUG,
        'cors_allowed_origins': settings.CORS_ALLOWED_ORIGINS[:3] if settings.CORS_ALLOWED_ORIGINS else [],
    })


    

#@csrf_exempt
class CustomGoogleCallbackView(OAuth2CallbackView):
    adapter_class = GoogleOAuth2Adapter

    def dispatch(self, request, *args, **kwargs):
        logger.debug("Received callback request: %s", request.GET)
        try:
            response = super().dispatch(request, *args, **kwargs)
            user = request.user
            if user.is_authenticated:
                user.auth_provider = 'google'
                user.is_verified = True
                user.save()

                refresh = RefreshToken.for_user(user)
                redirect_url = (
                    f'{settings.FRONTEND_URL}/auth/callback?'
                    f'access_token={str(refresh.access_token)}&'
                    f'refresh_token={str(refresh)}&'
                    f'email={user.email}'  # Ajouter l'email
                )
                logger.debug("Redirecting to: %s", redirect_url)
                return redirect(redirect_url)
            return response
        except Exception as e:
            logger.error("Error in CustomGoogleCallbackView: %s", str(e))
            # Vue Django (pas DRF) : une Response DRF ne peut pas être rendue ici.
            return JsonResponse({'error': f'Erreur lors du callback: {str(e)}'}, status=400)


# users/views.py - AJOUTEZ cette vue
class FacebookLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        logger.debug("📱 Requête Facebook reçue: %s", request.data)

        # 1️⃣ Récupération du token OU du code
        access_token = request.data.get("access_token")
        code = request.data.get("code")
        redirect_uri = request.data.get("redirect_uri", f"{settings.FRONTEND_URL}/auth/facebook/callback")
        
        # 2️⃣ Vérification configuration
        facebook_app_id = settings.SOCIAL_AUTH_FACEBOOK_KEY
        facebook_app_secret = settings.SOCIAL_AUTH_FACEBOOK_SECRET
        
        if not facebook_app_id or not facebook_app_secret:
            logger.critical("❌ Configuration Facebook manquante")
            return Response(
                {"error": "La connexion Facebook n'est pas disponible pour le moment."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # 3️⃣ Si on a un CODE, l'échanger contre un ACCESS TOKEN
        if code and not access_token:
            try:
                logger.info("🔄 Échange du code contre un token...")
                token_url = "https://graph.facebook.com/v18.0/oauth/access_token"
                params = {
                    'client_id': facebook_app_id,
                    'client_secret': facebook_app_secret,
                    'redirect_uri': redirect_uri,
                    'code': code
                }
                
                response = requests.get(token_url, params=params)
                token_data = response.json()
                
                if 'error' in token_data:
                    logger.error("❌ Erreur échange code: %s", token_data)
                    return Response(
                        {"error": token_data['error'].get('message', 'Erreur échange code')},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                access_token = token_data['access_token']
                logger.info("✅ Code échangé avec succès")
                
            except Exception as e:
                logger.error("❌ Exception échange code: %s", str(e))
                return Response(
                    {"error": f"Erreur échange code: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # 4️⃣ Vérifier qu'on a un token
        if not access_token:
            logger.error("❌ Token ou code manquant")
            return Response(
                {"error": "access_token ou code requis"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 5️⃣ Validation du token auprès de Facebook
        try:
            # Appel à l'API Facebook pour vérifier le token
            debug_token_url = "https://graph.facebook.com/debug_token"
            params = {
                'input_token': access_token,
                'access_token': f"{facebook_app_id}|{facebook_app_secret}"
            }
            
            response = requests.get(debug_token_url, params=params)
            debug_data = response.json()
            
            if 'error' in debug_data or not debug_data.get('data', {}).get('is_valid'):
                logger.error("❌ Token Facebook invalide: %s", debug_data)
                return Response(
                    {"error": "Token Facebook invalide ou expiré"},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            
            # 6️⃣ Récupération des informations utilisateur
            user_info_url = "https://graph.facebook.com/v18.0/me"
            params = {
                'access_token': access_token,
                'fields': 'id,name,email,first_name,last_name,picture'
            }
            
            user_response = requests.get(user_info_url, params=params)
            user_data = user_response.json()
            
            if 'error' in user_data:
                logger.error("❌ Erreur récupération infos utilisateur: %s", user_data)
                return Response(
                    {"error": "Impossible de récupérer les informations utilisateur"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            
            # 7️⃣ Extraction des informations
            facebook_id = user_data.get("id")
            email = user_data.get("email")
            
            # Facebook peut ne pas retourner l'email
            if not email:
                email = f"facebook_{facebook_id}@facebook.com"
            
            first_name = user_data.get("first_name", "")
            last_name = user_data.get("last_name", "")
            
            logger.info("👤 Authentification Facebook réussie pour: %s", email)
            
            # 8️⃣ Récupération ou création de l'utilisateur
            try:
                # Chercher d'abord par SocialAccount
                try:
                    social_account = SocialAccount.objects.get(
                        provider='facebook', 
                        uid=facebook_id
                    )
                    user = social_account.user
                    created = False
                    logger.info("✅ Utilisateur Facebook existant")
                except SocialAccount.DoesNotExist:
                    # Chercher par email
                    user = User.objects.get(email=email)
                    
                    # Créer le SocialAccount pour lier Facebook
                    SocialAccount.objects.create(
                        user=user,
                        provider='facebook',
                        uid=facebook_id,
                        extra_data=user_data
                    )
                    created = False
                    logger.info("✅ Utilisateur existant, compte Facebook lié")
                    
            except User.DoesNotExist:
                # Créer un nouvel utilisateur
                base_username = email.split("@")[0]
                username = base_username
                counter = 1

                while User.objects.filter(username=username).exists():
                    username = f"{base_username}_{counter}"
                    counter += 1

                user = User.objects.create(
                    email=email,
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    phone_full=None,  
                    is_verified=True,
                    is_active=True,
                    auth_provider="facebook",
                )
                
                # Créer le SocialAccount
                SocialAccount.objects.create(
                    user=user,
                    provider='facebook',
                    uid=facebook_id,
                    extra_data=user_data
                )
                created = True
                logger.info("🆕 Nouvel utilisateur Facebook créé")

            # 9️⃣ Mise à jour des informations
            user.auth_provider = "facebook"
            user.is_verified = True
            user.is_active = True
            
            if not user.first_name:
                user.first_name = first_name
            if not user.last_name:
                user.last_name = last_name
                
            user.save()

            # 🔟 Génération des tokens JWT
            refresh = RefreshToken.for_user(user)

            return Response(
                {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "user_id": user.id,
                    "id": user.id,  # compatibilité frontend
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "full_name": user.get_full_name(),
                    "is_new_user": created,
                    "message": "Connexion Facebook réussie",
                },
                status=status.HTTP_200_OK,
            )
            
        except requests.RequestException as e:
            logger.error("❌ Erreur réseau avec Facebook: %s", str(e))
            return Response(
                {"error": "Erreur de connexion avec Facebook"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception as e:
            logger.error("❌ Erreur inattendue Facebook: %s", str(e), exc_info=True)
            return Response(
                {"error": f"Erreur lors de l'authentification Facebook: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )


class AppleLoginView(APIView):
    def post(self, request, *args, **kwargs):
        logger.debug("Requête reçue: %s", request.data)
        id_token = request.data.get('id_token')
        first_name = request.data.get('first_name', '')
        last_name = request.data.get('last_name', '')
        if not id_token:
            logger.error("id_token manquant")
            return Response({'error': 'id_token requis'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            adapter = AppleOAuth2Adapter(request)
            app = adapter.get_provider().get_app(request)
            token = adapter.parse_token({'id_token': id_token})
            token.app = app
            login = adapter.complete_login(request, app, token, response=token)
            login.token = token

            user = login.user
            if first_name and last_name:
                user.first_name = first_name
                user.last_name = last_name
            user.auth_provider = 'apple'
            user.is_verified = True
            user.save()

            refresh = RefreshToken.for_user(user)
            return Response({
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'email': user.email,
                'user': UserSerializer(user).data
            }, status=status.HTTP_200_OK)
        except OAuth2Error as e:
            logger.error("Erreur Apple OAuth: %s", str(e))
            return Response({'error': f'Erreur de connexion Apple: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)
