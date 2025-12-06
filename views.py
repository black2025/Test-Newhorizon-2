from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import models
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import Player, Game, Answer
from .serializers import PlayerSerializer, GameSerializer

# Simple in-memory waiting list (in production, use Redis or database)
waiting_players = []


class PlayerViewSet(viewsets.ModelViewSet):
    """
    ViewSet for creating and managing players.
    """
    queryset = Player.objects.all()
    serializer_class = PlayerSerializer

    def get_permissions(self):
        """
        Allow anyone to create players, but require authentication for other operations.
        """
        if self.action == 'create':
            return [AllowAny()]
        return super().get_permissions()


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def matchmaking_start(request):
    """
    API endpoint for matchmaking.
    Accepts player_id via GET parameter or POST data.
    Adds player to waiting list and checks for match.
    If match found, creates a new game and returns game_id.
    """
    # Get player_id from request
    if request.method == 'GET':
        player_id = request.GET.get('player_id')
    else:  # POST
        player_id = request.data.get('player_id')

    if not player_id:
        return Response(
            {'error': 'player_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Validate player exists
    try:
        player = Player.objects.get(id=player_id)
    except Player.DoesNotExist:
        return Response(
            {'error': 'Player not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    # Check if player is already in a waiting or active game
    active_games = Game.objects.filter(
        models.Q(player1=player) | models.Q(player2=player),
        status__in=['WAITING', 'IN_PROGRESS']
    )

    if active_games.exists():
        return Response(
            {'error': 'Player is already in an active game'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Check if player is already in waiting list
    if player_id in waiting_players:
        return Response(
            {'message': 'Player already in matchmaking queue'},
            status=status.HTTP_200_OK
        )

    # Add player to waiting list
    waiting_players.append(player_id)

    # Check for match
    if len(waiting_players) >= 2:
        # Get two players from waiting list
        player1_id = waiting_players.pop(0)
        player2_id = waiting_players.pop(0)

        try:
            player1 = Player.objects.get(id=player1_id)
            player2 = Player.objects.get(id=player2_id)

            # Create new game
            game = Game.objects.create(
                player1=player1,
                player2=player2,
                status='WAITING',  # Could be set to IN_PROGRESS immediately if desired
                current_question_index=0
            )

            serializer = GameSerializer(game)
            return Response({
                'message': 'Match found! Game created.',
                'game_id': game.id,
                'game': serializer.data
            }, status=status.HTTP_201_CREATED)

        except Player.DoesNotExist:
            # One of the players doesn't exist anymore, put the valid one back
            if player_id != player1_id and player1_id in Player.objects.values_list('id', flat=True):
                waiting_players.insert(0, player1_id)
            return Response(
                {'error': 'Error creating game - player not found'},
                status=status.HTTP_400_BAD_REQUEST
            )

    # No match found yet
    return Response({
        'message': 'Added to matchmaking queue. Waiting for opponent...',
        'queue_position': len(waiting_players)
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_game_state(request, game_id):
    """
    GET endpoint to fetch the latest state of a specific game.
    Returns game details including current question, scores, and player status.
    """
    try:
        game = Game.objects.get(id=game_id)
    except Game.DoesNotExist:
        return Response(
            {'error': 'Game not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = GameSerializer(game)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([AllowAny])
def submit_answer(request):
    """
    POST endpoint to submit an answer for a game.
    Accepts game_id, player_id, and answer.
    Updates Answer model, checks correctness, and advances game state.
    Returns the updated game state.
    """
    game_id = request.data.get('game_id')
    player_id = request.data.get('player_id')
    submitted_answer = request.data.get('answer')

    # Validate required fields
    if not all([game_id, player_id, submitted_answer]):
        return Response(
            {'error': 'game_id, player_id, and answer are required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Validate game exists
    try:
        game = Game.objects.get(id=game_id)
    except Game.DoesNotExist:
        return Response(
            {'error': 'Game not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    # Validate player exists and is in this game
    try:
        player = Player.objects.get(id=player_id)
    except Player.DoesNotExist:
        return Response(
            {'error': 'Player not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    if player not in [game.player1, game.player2]:
        return Response(
            {'error': 'Player is not part of this game'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Check if game is in progress
    if game.status not in ['WAITING', 'IN_PROGRESS']:
        return Response(
            {'error': 'Game is not active'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Get current question
    current_question = game.get_current_question()
    if not current_question:
        return Response(
            {'error': 'No questions available'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Start game if it's still waiting
    if game.status == 'WAITING':
        game.start_game()

    # Check if player already answered this question
    existing_answer = Answer.objects.filter(
        game=game,
        player=player,
        question=current_question
    ).first()

    if existing_answer:
        return Response(
            {'error': 'Player has already answered this question'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Create the answer record
    answer = Answer.objects.create(
        game=game,
        player=player,
        question=current_question,
        submitted_answer=submitted_answer.strip()
    )

    # Check if both players have answered the current question
    if game.both_players_answered_current():
        game.advance_to_next_question()

    # Return the updated game state
    serializer = GameSerializer(game)
    return Response({
        'message': 'Answer submitted successfully',
        'game_state': serializer.data
    }, status=status.HTTP_200_OK)
