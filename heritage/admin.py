"""
Admin panel configuration.

The Django Admin is where all CRUD (Create, Read, Update, Delete) operations
for cultural content happen. Log in at /admin/ with a superuser account.
"""
from django.contrib import admin, messages
from django.utils import timezone

from .models import (
    Contribution, CulturalItem, Festival, Food, HeritageTrail, Monument, QuizQuestion,
    Review, State, Suggestion, TrailStop,
)


class FestivalInline(admin.TabularInline):
    """Show a state's festivals directly on the State edit page."""
    model = Festival
    fields = ('name', 'month', 'region')
    extra = 0


@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ('name', 'state_type', 'capital', 'region', 'views')
    list_filter = ('state_type', 'region')
    search_fields = ('name', 'capital', 'description', 'traditions', 'history')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [FestivalInline]
    fieldsets = (
        ('Basic details', {'fields': ('name', 'slug', 'state_type', 'code', 'capital', 'region', 'location')}),
        ('Photo', {'fields': ('image', 'image_credit')}),
        ('Heritage information (shown on the map panel and state page)', {
            'fields': ('description', 'history', 'culture', 'famous_festivals', 'famous_food',
                       'traditions', 'dance_forms', 'art_forms', 'attractions'),
        }),
    )


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'region', 'month', 'views')
    list_filter = ('state',)
    search_fields = ('name', 'region', 'description')
    fieldsets = (
        (None, {'fields': ('name', 'state', 'region', 'month', 'date_guidance')}),
        ('Festival information', {'fields': ('description', 'cultural_significance')}),
        ('Photo', {'fields': ('image', 'image_credit')}),
    )


@admin.register(CulturalItem)
class CulturalItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'state')
    list_filter = ('category', 'state')
    search_fields = ('name', 'description')


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'region', 'is_vegetarian')
    list_filter = ('is_vegetarian', 'state')
    list_editable = ('is_vegetarian',)   # change veg / non-veg directly from the list
    search_fields = ('name', 'description', 'region')


@admin.register(Monument)
class MonumentAdmin(admin.ModelAdmin):
    list_display = ('name', 'location', 'period', 'is_unesco_site', 'views')
    list_filter = ('is_unesco_site', 'state')
    search_fields = ('name', 'location', 'built_by')
    fieldsets = (
        (None, {'fields': ('name', 'location', 'state', 'built_by', 'period', 'is_unesco_site')}),
        ('Visitor information', {
            'fields': (
                'latitude', 'longitude', 'visiting_hours', 'entry_fee', 'accessibility_info',
            ),
        }),
        ('Description and photo', {'fields': ('description', 'image', 'image_credit')}),
    )


# ---------------- Custom admin actions ----------------
@admin.action(description='Approve selected reviews (show on website)')
def approve_reviews(modeladmin, request, queryset):
    count = queryset.update(is_approved=True)
    modeladmin.message_user(request, f'{count} review(s) approved.', messages.SUCCESS)


@admin.action(description='Hide selected reviews')
def hide_reviews(modeladmin, request, queryset):
    count = queryset.update(is_approved=False)
    modeladmin.message_user(request, f'{count} review(s) hidden.', messages.WARNING)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'rating', 'festival', 'monument', 'is_approved', 'created_at')
    list_filter = ('is_approved', 'rating')
    search_fields = ('name', 'comment')
    actions = [approve_reviews, hide_reviews]
    readonly_fields = ('created_at',)


@admin.action(description='Mark selected suggestions as reviewed')
def mark_reviewed(modeladmin, request, queryset):
    count = queryset.update(is_reviewed=True)
    modeladmin.message_user(request, f'{count} suggestion(s) marked as reviewed.', messages.SUCCESS)


@admin.register(Suggestion)
class SuggestionAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'user', 'is_reviewed', 'created_at')
    list_filter = ('is_reviewed',)
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'
    actions = [mark_reviewed]


@admin.register(Contribution)
class ContributionAdmin(admin.ModelAdmin):
    list_display = (
        'target_name', 'target_type', 'contribution_type', 'name', 'status', 'created_at',
    )
    list_filter = ('status', 'target_type', 'contribution_type')
    search_fields = ('target_name', 'name', 'email', 'suggested_content')
    readonly_fields = ('created_at', 'reviewed_at')
    actions = ['accept_contributions', 'reject_contributions']
    fieldsets = (
        ('Submission', {
            'fields': (
                'name', 'email', 'user', 'target_type', 'target_name',
                'contribution_type', 'field_name', 'suggested_content', 'source_url',
            ),
        }),
        ('Editorial review', {'fields': ('status', 'reviewer_note', 'created_at', 'reviewed_at')}),
    )

    @admin.action(description='Accept selected contributions for editorial update')
    def accept_contributions(self, request, queryset):
        count = queryset.update(status='accepted', reviewed_at=timezone.now())
        self.message_user(
            request,
            f'{count} contribution(s) accepted. Update the heritage records separately to publish them.',
            messages.SUCCESS,
        )

    @admin.action(description='Reject selected contributions')
    def reject_contributions(self, request, queryset):
        count = queryset.update(status='rejected', reviewed_at=timezone.now())
        self.message_user(request, f'{count} contribution(s) rejected.', messages.WARNING)


@admin.register(HeritageTrail)
class HeritageTrailAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'created_at', 'updated_at')
    search_fields = ('name', 'user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(TrailStop)
class TrailStopAdmin(admin.ModelAdmin):
    list_display = ('trail', 'content_type', 'object_id', 'day_number', 'position')
    list_filter = ('content_type',)


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ('question', 'category', 'correct_option')
    list_filter = ('category',)
    search_fields = ('question',)
