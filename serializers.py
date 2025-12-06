from rest_framework import serializers
from django.db import models
from .models import Player, Game, Question, Answer


class PlayerSerializer(serializers.ModelSerializer):
    """
    Serializer for Player model.
    """
    class Meta:
        model = Player
        fields = ['id', 'name']


class GameSerializer(serializers.ModelSerializer):
    """
    Serializer for Game model that includes player details and game state.
    """
    player1 = PlayerSerializer(read_only=True)
    player2 = PlayerSerializer(read_only=True)
    player1_score = serializers.SerializerMethodField()
    player2_score = serializers.SerializerMethodField()
    current_question = serializers.SerializerMethodField()
    player1_answered_current = serializers.SerializerMethodField()
    player2_answered_current = serializers.SerializerMethodField()

    def get_player1_score(self, obj):
        """Calculate player1's current score"""
        return obj.get_player_score(obj.player1)

    def get_player2_score(self, obj):
        """Calculate player2's current score"""
        return obj.get_player_score(obj.player2)

    def get_current_question(self, obj):
        """Get the current question for the game"""
        try:
            # Assuming questions are ordered by ID and we want to cycle through them
            questions = list(Question.objects.all().order_by('id'))
            if questions and obj.current_question_index < len(questions):
                question = questions[obj.current_question_index]
                return QuestionSerializer(question).data
        except Question.DoesNotExist:
            pass
        return None

    def get_player1_answered_current(self, obj):
        """Check if player1 has answered the current question"""
        if not hasattr(obj, '_current_question_id'):
            current_q = self.get_current_question(obj)
            obj._current_question_id = current_q['id'] if current_q else None

        if obj._current_question_id:
            return Answer.objects.filter(
                game=obj,
                player=obj.player1,
                question_id=obj._current_question_id
            ).exists()
        return False

    def get_player2_answered_current(self, obj):
        """Check if player2 has answered the current question"""
        if not hasattr(obj, '_current_question_id'):
            current_q = self.get_current_question(obj)
            obj._current_question_id = current_q['id'] if current_q else None

        if obj._current_question_id:
            return Answer.objects.filter(
                game=obj,
                player=obj.player2,
                question_id=obj._current_question_id
            ).exists()
        return False

    class Meta:
        model = Game
        fields = [
            'id', 'player1', 'player2', 'status',
            'current_question_index', 'created_at',
            'started_at', 'finished_at', 'player1_score',
            'player2_score', 'current_question',
            'player1_answered_current', 'player2_answered_current'
        ]
        read_only_fields = ['id', 'created_at', 'started_at', 'finished_at']


class QuestionSerializer(serializers.ModelSerializer):
    """
    Serializer for Question model.
    """
    class Meta:
        model = Question
        fields = ['id', 'text', 'correct_answer']


class AnswerSerializer(serializers.ModelSerializer):
    """
    Serializer for Answer model.
    """
    player = PlayerSerializer(read_only=True)
    question = QuestionSerializer(read_only=True)

    class Meta:
        model = Answer
        fields = [
            'id', 'game', 'player', 'question',
            'submitted_answer', 'is_correct', 'submission_time'
        ]
        read_only_fields = ['id', 'is_correct', 'submission_time']
