"""
Database models for Bharat Heritage Hub.

Each class below becomes one table in the SQLite database.
Cultural content (states, festivals, art, food, monuments) is managed by the
admin through the Django Admin Panel. Suggestions come from website visitors.
"""
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

CREDIT_HELP = 'Photo credit shown under the image, e.g. "Photo: A. Kumar, CC BY-SA 4.0, via Wikimedia Commons"'


def split_comma_list(text):
    """Turn 'a, b, c' into ['a', 'b', 'c'] (used to show tags/badges)."""
    return [item.strip() for item in text.split(',') if item.strip()]


class State(models.Model):
    REGION_CHOICES = [
        ('North', 'North India'),
        ('South', 'South India'),
        ('East', 'East India'),
        ('West', 'West India'),
        ('Northeast', 'Northeast India'),
        ('Central', 'Central India'),
    ]

    TYPE_CHOICES = [('State', 'State'), ('UT', 'Union Territory')]

    name = models.CharField(max_length=100, unique=True)
    # slug = URL-friendly name, e.g. "tamil-nadu". The India map uses it to find the record.
    slug = models.SlugField(max_length=80, unique=True, null=True, blank=True)
    state_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='State')
    code = models.CharField(max_length=5, blank=True, help_text='ISO 3166-2 code, e.g. RJ')
    capital = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=20, choices=REGION_CHOICES, default='North')
    location = models.CharField(max_length=255, blank=True, help_text='Geographical location')
    description = models.TextField()
    history = models.TextField(blank=True)
    culture = models.TextField(blank=True, help_text='Cultural identity')
    image = models.ImageField(upload_to='states/', blank=True)
    image_credit = models.CharField(max_length=300, blank=True, help_text=CREDIT_HELP)
    famous_food = models.CharField(max_length=255, help_text='Separate items with commas')
    famous_festivals = models.CharField(max_length=255, help_text='Separate items with commas')
    traditions = models.TextField(help_text='Separate items with commas')
    dance_forms = models.CharField(max_length=255, blank=True, help_text='Separate items with commas')
    art_forms = models.CharField(max_length=255, blank=True, help_text='Separate items with commas')
    attractions = models.CharField(max_length=300, blank=True, help_text='Famous places, separated by commas')
    views = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('state_detail', args=[self.pk])

    def dance_list(self):
        return split_comma_list(self.dance_forms)

    def art_list(self):
        return split_comma_list(self.art_forms)

    def attraction_list(self):
        return split_comma_list(self.attractions)

    def food_list(self):
        return split_comma_list(self.famous_food)

    def festival_list(self):
        return split_comma_list(self.famous_festivals)

    def tradition_list(self):
        return split_comma_list(self.traditions)


class Festival(models.Model):
    name = models.CharField(max_length=100, unique=True)
    # A festival may belong to one state, or be celebrated all over India (state left empty)
    state = models.ForeignKey(
        State, on_delete=models.SET_NULL, null=True, blank=True, related_name='festivals'
    )
    region = models.CharField(
        max_length=150, help_text='Where it is celebrated, e.g. "All over India"'
    )
    month = models.CharField(max_length=50, blank=True, help_text='Usual month(s) of celebration')
    description = models.TextField()
    cultural_significance = models.TextField()
    date_guidance = models.TextField(
        blank=True,
        help_text='Typical or current-year dates; note when dates vary each year.',
    )
    image = models.ImageField(upload_to='festivals/', blank=True)
    image_credit = models.CharField(max_length=300, blank=True, help_text=CREDIT_HELP)
    views = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('festival_detail', args=[self.pk])

    def approved_reviews(self):
        return self.reviews.filter(is_approved=True)


class CulturalItem(models.Model):
    CATEGORY_CHOICES = [
        ('Dance', 'Dance'),
        ('Art', 'Art'),
        ('Music', 'Music'),
        ('Handicraft', 'Handicraft'),
    ]

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    state = models.ForeignKey(
        State, on_delete=models.SET_NULL, null=True, blank=True, related_name='cultural_items'
    )
    description = models.TextField()
    image = models.ImageField(upload_to='culture/', blank=True)
    image_credit = models.CharField(max_length=300, blank=True, help_text=CREDIT_HELP)

    class Meta:
        ordering = ['category', 'name']

    def __str__(self):
        return f'{self.name} ({self.category})'

    def get_absolute_url(self):
        return reverse('culture_detail', args=[self.pk])


class Food(models.Model):
    name = models.CharField(max_length=100, unique=True)
    state = models.ForeignKey(
        State, on_delete=models.SET_NULL, null=True, blank=True, related_name='foods'
    )
    region = models.CharField(max_length=150, blank=True, help_text='Used when no state is selected')
    is_vegetarian = models.BooleanField(default=True)
    description = models.TextField()
    image = models.ImageField(upload_to='food/', blank=True)
    image_credit = models.CharField(max_length=300, blank=True, help_text=CREDIT_HELP)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Food items'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('food_detail', args=[self.pk])

    def origin(self):
        """Return the state name, or the region text if no state is linked."""
        if self.state:
            return self.state.name
        return self.region or 'India'


class Monument(models.Model):
    name = models.CharField(max_length=150, unique=True)
    location = models.CharField(max_length=150)
    state = models.ForeignKey(
        State, on_delete=models.SET_NULL, null=True, blank=True, related_name='monuments'
    )
    built_by = models.CharField(max_length=150, blank=True)
    period = models.CharField(max_length=100, blank=True, help_text='e.g. "1632 - 1653"')
    is_unesco_site = models.BooleanField(default=False, verbose_name='UNESCO World Heritage Site')
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    visiting_hours = models.CharField(max_length=250, blank=True)
    entry_fee = models.CharField(max_length=250, blank=True)
    accessibility_info = models.TextField(blank=True)
    description = models.TextField()
    image = models.ImageField(upload_to='monuments/', blank=True)
    image_credit = models.CharField(max_length=300, blank=True, help_text=CREDIT_HELP)
    views = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('monument_detail', args=[self.pk])

    def approved_reviews(self):
        return self.reviews.filter(is_approved=True)


class HeritageTrail(models.Model):
    """A private, user-owned itinerary of heritage records."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='heritage_trails'
    )
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', 'name']

    def __str__(self):
        return f'{self.name} ({self.user})'


class TrailStop(models.Model):
    """A heritage record scheduled for a day in a user's trail."""
    trail = models.ForeignKey(HeritageTrail, on_delete=models.CASCADE, related_name='stops')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    day_number = models.PositiveIntegerField(default=1)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['day_number', 'position', 'pk']
        constraints = [
            models.UniqueConstraint(
                fields=['trail', 'content_type', 'object_id'],
                name='unique_heritage_item_per_trail',
            ),
            models.CheckConstraint(
                condition=models.Q(day_number__gte=1),
                name='trail_stop_day_number_positive',
            ),
        ]

    def __str__(self):
        return f'{self.content_object} - Day {self.day_number}'


class Contribution(models.Model):
    """A community correction or local story awaiting editorial review."""
    TARGET_CHOICES = [
        ('state', 'State or Union Territory'),
        ('festival', 'Festival'),
        ('monument', 'Monument'),
        ('cultural_item', 'Art, dance, music or handicraft'),
        ('food', 'Food'),
    ]
    CONTRIBUTION_CHOICES = [
        ('correction', 'Correction or additional information'),
        ('local_story', 'Local story or tradition'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending review'),
        ('accepted', 'Accepted for editorial update'),
        ('rejected', 'Not accepted'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='heritage_contributions',
    )
    name = models.CharField(max_length=100)
    email = models.EmailField()
    target_type = models.CharField(max_length=20, choices=TARGET_CHOICES)
    target_name = models.CharField(max_length=150)
    contribution_type = models.CharField(max_length=20, choices=CONTRIBUTION_CHOICES)
    field_name = models.CharField(max_length=100, blank=True)
    suggested_content = models.TextField()
    source_url = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewer_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_contribution_type_display()}: {self.target_name} ({self.get_status_display()})'


class Suggestion(models.Model):
    """Suggestions submitted by visitors through the Contact page."""
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=150)
    message = models.TextField()
    # Filled in automatically when a logged-in user sends a suggestion
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='suggestions'
    )
    is_reviewed = models.BooleanField(default=False, verbose_name='Reviewed by admin')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.subject} - {self.name}'


class Review(models.Model):
    """
    A visitor's rating and comment on a festival OR a monument.
    Reviews are hidden until the admin approves them (moderation).
    """
    RATING_CHOICES = [(i, f'{i} star' + ('s' if i > 1 else '')) for i in range(1, 6)]

    festival = models.ForeignKey(
        Festival, on_delete=models.CASCADE, null=True, blank=True, related_name='reviews'
    )
    monument = models.ForeignKey(
        Monument, on_delete=models.CASCADE, null=True, blank=True, related_name='reviews'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='heritage_reviews'
    )
    name = models.CharField(max_length=100)
    rating = models.PositiveSmallIntegerField(
        choices=RATING_CHOICES, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(max_length=500)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            # Database rule: a review must belong to exactly ONE festival or ONE monument
            models.CheckConstraint(
                condition=(
                    models.Q(festival__isnull=False, monument__isnull=True)
                    | models.Q(festival__isnull=True, monument__isnull=False)
                ),
                name='review_for_exactly_one_item',
            ),
        ]

    def __str__(self):
        return f'{self.name} - {self.rating}/5 on {self.festival or self.monument}'


class QuizQuestion(models.Model):
    """A multiple-choice question for the Heritage Quiz."""
    OPTION_CHOICES = [('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')]
    CATEGORY_CHOICES = [
        ('States', 'States'),
        ('Festivals', 'Festivals'),
        ('Art & Dance', 'Art & Dance'),
        ('Food', 'Food'),
        ('Monuments', 'Monuments'),
    ]

    question = models.CharField(max_length=255, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    option_a = models.CharField(max_length=150)
    option_b = models.CharField(max_length=150)
    option_c = models.CharField(max_length=150)
    option_d = models.CharField(max_length=150)
    correct_option = models.CharField(max_length=1, choices=OPTION_CHOICES)
    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ['category', 'id']

    def __str__(self):
        return self.question

    def options(self):
        """List of (letter, text) pairs, used to build the radio buttons."""
        return [
            ('A', self.option_a), ('B', self.option_b),
            ('C', self.option_c), ('D', self.option_d),
        ]

    def option_text(self, letter):
        return dict(self.options()).get(letter, '')
