from django.db import models
from django.utils import timezone


class Player(models.Model):
    """
    Stores user details for players participating in quiz games.
    """
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class Question(models.Model):
    """
    Stores quiz questions with their correct answers.
    """
    text = models.TextField()
    correct_answer = models.CharField(max_length=200)

    def __str__(self):
        return self.text[:50] + "..." if len(self.text) > 50 else self.text

    class Meta:
        ordering = ['id']


class Game(models.Model):
    """
    Stores the game state for 1v1 quiz matches.
    """
    STATUS_CHOICES = [
        ('WAITING', 'Waiting for players'),
        ('IN_PROGRESS', 'Game in progress'),
        ('FINISHED', 'Game finished'),
    ]

    player1 = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='games_as_player1'
    )
    player2 = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='games_as_player2'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='WAITING'
    )
    current_question_index = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    def get_player_score(self, player):
        """
        Calculate the current score for a player in this game.
        """
        return Answer.objects.filter(
            game=self,
            player=player,
            is_correct=True
        ).count()

    def get_current_question(self):
        """
        Get the current question for this game.
        """
        try:
            questions = list(Question.objects.all().order_by('id'))
            if questions and self.current_question_index < len(questions):
                return questions[self.current_question_index]
        except Question.DoesNotExist:
            pass
        return None

    def both_players_answered_current(self):
        """
        Check if both players have answered the current question.
        """
        current_question = self.get_current_question()
        if not current_question:
            return False

        player1_answered = Answer.objects.filter(
            game=self,
            player=self.player1,
            question=current_question
        ).exists()

        player2_answered = Answer.objects.filter(
            game=self,
            player=self.player2,
            question=current_question
        ).exists()

        return player1_answered and player2_answered

    def advance_to_next_question(self):
        """
        Advance to the next question or finish the game.
        """
        total_questions = Question.objects.count()
        if self.current_question_index + 1 >= total_questions:
            # Game finished
            self.status = 'FINISHED'
            self.finished_at = timezone.now()
        else:
            # Next question
            self.current_question_index += 1
        self.save()

    def start_game(self):
        """
        Start the game if it's in WAITING status.
        """
        if self.status == 'WAITING':
            self.status = 'IN_PROGRESS'
            self.started_at = timezone.now()
            self.save()

    def __str__(self):
        return f"Game: {self.player1} vs {self.player2} ({self.status})"

    class Meta:
        ordering = ['-created_at']


class Answer(models.Model):
    """
    Stores player answers for each question in a game.
    """
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    submitted_answer = models.CharField(max_length=200)
    is_correct = models.BooleanField()
    submission_time = models.DateTimeField(default=timezone.now)

    def save(self, *args, **kwargs):
        # Automatically determine if answer is correct
        if not self.is_correct:
            self.is_correct = self.submitted_answer.strip().lower() == self.question.correct_answer.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.player} answered: {self.submitted_answer} ({'Correct' if self.is_correct else 'Incorrect'})"

    class Meta:
        ordering = ['submission_time']
        # Ensure a player can only answer a question once per game
        unique_together = ['game', 'player', 'question']
