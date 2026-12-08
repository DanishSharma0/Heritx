"""
Views for Bharat Heritage Hub.

Every view is a simple function: it reads data from the database using the
Django ORM, then renders a template with that data (the "context").
"""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, F, Max, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import chatbot
from .forms import (
    ContributionForm, HeritageTrailForm, QuizForm, ReviewForm, SuggestionForm, TrailAddForm,
)
from .india import STATE_COUNT, UT_COUNT
from .models import (
    Contribution, CulturalItem, Festival, Food, HeritageTrail, Monument, QuizQuestion,
    State, Suggestion, TrailStop,
)
from .templatetags.heritage_extras import photo_url

# Files created by "python manage.py fetch_heritage_assets"
MAP_FILE = Path(settings.BASE_DIR) / 'templates' / 'includes' / 'india_map_svg.html'
HERO_FILE = Path(settings.MEDIA_ROOT) / 'site' / 'hero.jpg'
FEATURED_JOURNEY_FILE = Path(settings.MEDIA_ROOT) / 'site' / 'featured-journey.jpg'
CREDITS_FILE = Path(settings.MEDIA_ROOT) / 'photo_credits.json'

QUIZ_LENGTH = 5   # number of questions in one quiz
TRAIL_ITEM_MODELS = {
    'state': State,
    'festival': Festival,
    'monument': Monument,
    'culture': CulturalItem,
    'food': Food,
}


# ------------------------------------------------------------------ helpers
def paginate(request, queryset, per_page):
    """Return one page of results. ?page=2 in the URL selects the page."""
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get('page'))


def gallery(*groups, limit=8):
    """Collect records that have a photo, for the "Related photographs" strip."""
    photos, seen = [], set()
    for group in groups:
        for obj in group:
            if obj.image and obj.image.name not in seen:
                seen.add(obj.image.name)
                photos.append(obj)
            if len(photos) >= limit:
                return photos
    return photos


def map_context():
    """Everything the India map section needs."""
    return {
        'map_available': MAP_FILE.exists(),
        'map_states': State.objects.order_by('state_type', 'name').only('name', 'slug', 'state_type'),
    }


def hero_context():
    """The home page photo (downloaded by fetch_heritage_assets) and its credit."""
    if not HERO_FILE.exists():
        return {}
    credit = ''
    source_url = ''
    try:
        info = json.loads(CREDITS_FILE.read_text(encoding='utf-8')).get('site/hero.jpg', {})
        if info:
            credit = f"Photo: {info['author']} (resized), {info['licence']}, via Wikimedia Commons"
            source_url = info.get('page_url', '')
    except (OSError, ValueError, KeyError):
        pass
    return {
        'hero_url': settings.MEDIA_URL + 'site/hero.jpg?v=4',
        'hero_credit': credit,
        'hero_source_url': source_url,
    }


def add_view(model, pk):
    """Increase the view counter by 1 using an F() expression (done inside the database)."""
    model.objects.filter(pk=pk).update(views=F('views') + 1)


def review_section(request, obj, field_name):
    """
    Shared logic for the review form on festival and monument pages.
    Returns (form, response). If response is not None the view must return it.
    """
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)      # create the object but do not save yet
            setattr(review, field_name, obj)      # link it to this festival / monument
            if request.user.is_authenticated:
                review.user = request.user
            review.save()
            messages.success(
                request,
                'Thank you for your review! It will appear here after the admin approves it.'
            )
            return form, redirect(obj)            # redirect() uses get_absolute_url()
        messages.error(request, 'Your review could not be submitted. Please check the form.')
        return form, None

    add_view(type(obj), obj.pk)                   # count only normal page visits (GET)
    initial = {}
    if request.user.is_authenticated:
        initial['name'] = request.user.get_full_name() or request.user.username
    return ReviewForm(initial=initial), None


def trail_action_context(request):
    if not request.user.is_authenticated:
        return {'user_has_trails': False}
    form = TrailAddForm(request.user)
    return {
        'trail_form': form,
        'user_has_trails': form.fields['trail'].queryset.exists(),
    }


def next_trail_position(trail, day_number):
    last_position = trail.stops.filter(day_number=day_number).aggregate(
        last_position=Max('position')
    )['last_position']
    return 0 if last_position is None else last_position + 1


# ------------------------------------------------------------------ pages
def home(request):
    context = {
        'explore_states': State.objects.order_by('-views', 'name')[:6],
        'portal_intro_mode': settings.PORTAL_INTRO_MODE,
        'featured_journey_image': (
            settings.MEDIA_URL + 'site/featured-journey.jpg?v=1'
            if FEATURED_JOURNEY_FILE.exists() else ''
        ),
        'monuments': Monument.objects.order_by('-views', 'name')[:4],
        'featured_festivals': Festival.objects.select_related('state').order_by('-views', 'name')[:4],
        'foods': Food.objects.select_related('state').order_by('?')[:4],
        'art_forms': CulturalItem.objects.select_related('state').order_by('?')[:4],
        # Heritage statistics (animated counters)
        'states_total': STATE_COUNT,
        'uts_total': UT_COUNT,
        'state_count': State.objects.count(),
        'festival_count': Festival.objects.count(),
        'culture_count': CulturalItem.objects.count() + Food.objects.count(),
        'monument_count': Monument.objects.count(),
        'quiz_count': QuizQuestion.objects.count(),
    }
    context.update(map_context())
    context.update(hero_context())
    return render(request, 'home.html', context)


def india_map(request):
    """Full-page interactive map of India."""
    context = map_context()
    context['state_total'] = State.objects.filter(state_type='State').count()
    context['ut_total'] = State.objects.filter(state_type='UT').count()
    return render(request, 'map.html', context)


def _names(objects):
    return [{'name': o.name, 'url': o.get_absolute_url()} for o in objects]


@require_GET
def state_api(request, slug):
    """
    JSON data for one state, used by the interactive map when a state is clicked.
    Everything comes from the database (State record + linked records).
    """
    try:
        state = State.objects.get(slug=slug)
    except State.DoesNotExist:
        return JsonResponse({'error': 'This state is not in the database yet. Run load_sample_data.'}, status=404)

    monuments = list(state.monuments.all())
    monuments += list(Monument.objects.filter(state__isnull=True, location__icontains=state.name))
    festivals = list(state.festivals.all())
    foods = list(state.foods.all())
    culture = list(state.cultural_items.all())
    photos = [{
        'url': photo_url(obj), 'title': obj.name, 'credit': obj.image_credit, 'link': obj.get_absolute_url(),
    } for obj in gallery([state], monuments, festivals, culture, foods, limit=7)]

    data = {
        'name': state.name, 'slug': state.slug, 'type': state.get_state_type_display(),
        'capital': state.capital, 'region': state.get_region_display(), 'location': state.location,
        'description': state.description, 'history': state.history, 'culture': state.culture,
        'festivals': state.festival_list(), 'food': state.food_list(), 'dance': state.dance_list(),
        'art': state.art_list(), 'attractions': state.attraction_list(), 'traditions': state.tradition_list(),
        'url': state.get_absolute_url(), 'image': photo_url(state), 'image_credit': state.image_credit,
        'photos': photos,
        'records': {
            'monuments': _names(monuments), 'festivals': _names(festivals),
            'foods': _names(foods), 'culture': _names(culture),
        },
    }
    return JsonResponse(data)


@require_POST
def chatbot_api(request):
    """The Heritage Assistant: receives {"message": "..."} and returns an answer from the database."""
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid request.'}, status=400)
    message = str(payload.get('message', ''))[:chatbot.MAX_MESSAGE_LENGTH]
    return JsonResponse(chatbot.answer(message, chatbot.build_knowledge_base()))


def about(request):
    context = {
        'state_count': State.objects.count(),
        'festival_count': Festival.objects.count(),
        'culture_count': CulturalItem.objects.count(),
        'food_count': Food.objects.count(),
        'monument_count': Monument.objects.count(),
        'suggestion_count': Suggestion.objects.count(),
    }
    return render(request, 'about.html', context)


def state_list(request):
    query = request.GET.get('q', '').strip()
    region = request.GET.get('region', '')
    state_type = request.GET.get('type', '')
    states = State.objects.all()

    if query:
        states = states.filter(
            Q(name__icontains=query)
            | Q(capital__icontains=query)
            | Q(description__icontains=query)
            | Q(traditions__icontains=query)
            | Q(famous_food__icontains=query)
            | Q(famous_festivals__icontains=query)
        )
    if region:
        states = states.filter(region=region)
    if state_type in ('State', 'UT'):
        states = states.filter(state_type=state_type)

    context = {
        'page_obj': paginate(request, states, 9),
        'query': query,
        'region': region,
        'regions': State.REGION_CHOICES,
        'state_type': state_type,
    }
    return render(request, 'states.html', context)


def state_detail(request, pk):
    # get_object_or_404 shows a "Page not found" page for an invalid id
    state = get_object_or_404(State, pk=pk)
    add_view(State, pk)
    festivals = state.festivals.all()
    cultural_items = state.cultural_items.all()
    foods = state.foods.all()
    monuments = state.monuments.all()
    context = {
        'state': state,
        'festivals': festivals,
        'cultural_items': cultural_items,
        'foods': foods,
        'monuments': monuments,
        'photos': gallery(monuments, festivals, cultural_items, foods),
        'nearby': State.objects.filter(region=state.region).exclude(pk=state.pk).order_by('?')[:4],
    }
    context.update(trail_action_context(request))
    return render(request, 'state_detail.html', context)


def festival_list(request):
    query = request.GET.get('q', '').strip()
    festivals = Festival.objects.select_related('state')

    if query:
        festivals = festivals.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(region__icontains=query)
            | Q(month__icontains=query)
            | Q(state__name__icontains=query)
        )

    context = {'page_obj': paginate(request, festivals, 9), 'query': query}
    return render(request, 'festivals.html', context)


def festival_detail(request, pk):
    festival = get_object_or_404(Festival.objects.select_related('state'), pk=pk)
    form, response = review_section(request, festival, 'festival')
    if response:
        return response

    reviews = festival.approved_reviews()
    context = {
        'festival': festival,
        'other_festivals': Festival.objects.exclude(pk=festival.pk).order_by('?')[:3],
        'photos': gallery(
            [festival.state] if festival.state else [],
            Festival.objects.exclude(pk=festival.pk).order_by('?')[:5],
            limit=6,
        ),
        'reviews': reviews,
        'average_rating': reviews.aggregate(avg=Avg('rating'))['avg'],
        'review_form': form,
    }
    context.update(trail_action_context(request))
    return render(request, 'festival_detail.html', context)


def art_list(request):
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '')
    items = CulturalItem.objects.select_related('state')

    if category:
        items = items.filter(category=category)
    if query:
        items = items.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(state__name__icontains=query)
        )

    context = {
        'page_obj': paginate(request, items, 9),
        'query': query,
        'category': category,
        'categories': CulturalItem.CATEGORY_CHOICES,
    }
    return render(request, 'art.html', context)


def culture_detail(request, pk):
    item = get_object_or_404(CulturalItem.objects.select_related('state'), pk=pk)
    related = CulturalItem.objects.filter(category=item.category).exclude(pk=item.pk)[:3]
    photos = gallery(
        CulturalItem.objects.filter(category=item.category).exclude(pk=item.pk),
        [item.state] if item.state else [],
        limit=6,
    )
    context = {'item': item, 'related': related, 'photos': photos}
    context.update(trail_action_context(request))
    return render(request, 'culture_detail.html', context)


def food_list(request):
    query = request.GET.get('q', '').strip()
    food_type = request.GET.get('type', '')
    foods = Food.objects.select_related('state')

    if query:
        foods = foods.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(region__icontains=query)
            | Q(state__name__icontains=query)
        )
    if food_type == 'veg':
        foods = foods.filter(is_vegetarian=True)
    elif food_type == 'nonveg':
        foods = foods.filter(is_vegetarian=False)

    context = {'page_obj': paginate(request, foods, 9), 'query': query, 'food_type': food_type}
    return render(request, 'food.html', context)


def food_detail(request, pk):
    food = get_object_or_404(Food.objects.select_related('state'), pk=pk)
    more = Food.objects.exclude(pk=food.pk).order_by('?')[:3]
    photos = gallery(
        Food.objects.filter(state=food.state).exclude(pk=food.pk) if food.state else [],
        [food.state] if food.state else [],
        Food.objects.exclude(pk=food.pk).order_by('?')[:6],
        limit=6,
    )
    context = {'food': food, 'more': more, 'photos': photos}
    context.update(trail_action_context(request))
    return render(request, 'food_detail.html', context)


def monument_list(request):
    query = request.GET.get('q', '').strip()
    unesco_only = request.GET.get('unesco') == '1'
    monuments = Monument.objects.select_related('state')

    if query:
        monuments = monuments.filter(
            Q(name__icontains=query) | Q(location__icontains=query) | Q(built_by__icontains=query)
        )
    if unesco_only:
        monuments = monuments.filter(is_unesco_site=True)

    context = {'page_obj': paginate(request, monuments, 6), 'query': query, 'unesco_only': unesco_only}
    return render(request, 'monuments.html', context)


def monument_detail(request, pk):
    monument = get_object_or_404(Monument.objects.select_related('state'), pk=pk)
    form, response = review_section(request, monument, 'monument')
    if response:
        return response

    reviews = monument.approved_reviews()
    context = {
        'monument': monument,
        'others': Monument.objects.exclude(pk=monument.pk)[:3],
        'photos': gallery(
            [monument.state] if monument.state else [],
            Monument.objects.filter(state=monument.state).exclude(pk=monument.pk) if monument.state else [],
            Monument.objects.exclude(pk=monument.pk),
            limit=6,
        ),
        'reviews': reviews,
        'average_rating': reviews.aggregate(avg=Avg('rating'))['avg'],
        'review_form': form,
    }
    context.update(trail_action_context(request))
    return render(request, 'monument_detail.html', context)


def contact(request):
    if request.method == 'POST':
        form = SuggestionForm(request.POST)
        if form.is_valid():
            suggestion = form.save(commit=False)
            if request.user.is_authenticated:
                suggestion.user = request.user
            suggestion.save()          # saves the row in the SQLite database
            messages.success(
                request,
                f'Thank you, {suggestion.name}! Your suggestion has been received.'
            )
            # Redirect after POST so refreshing the page does not resubmit the form
            return redirect('contact')
        messages.error(request, 'Please correct the errors below and submit again.')
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {'name': request.user.get_full_name() or request.user.username, 'email': request.user.email}
        form = SuggestionForm(initial=initial)

    return render(request, 'contact.html', {'form': form})


def contribution_submit(request):
    initial = {
        'target_type': request.GET.get('target_type', ''),
        'target_name': request.GET.get('target_name', ''),
        'contribution_type': request.GET.get('contribution_type', 'correction'),
    }
    if request.user.is_authenticated:
        initial.update({
            'name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
        })

    if request.method == 'POST':
        form = ContributionForm(request.POST)
        if form.is_valid():
            contribution = form.save(commit=False)
            if request.user.is_authenticated:
                contribution.user = request.user
            contribution.save()
            messages.success(
                request,
                'Thank you for contributing. Your submission is awaiting editorial review.',
            )
            if request.user.is_authenticated:
                return redirect('profile')
            return redirect('contribution_submit')
        messages.error(request, 'Please correct the errors below and submit again.')
    else:
        form = ContributionForm(initial=initial)

    return render(request, 'contribution_form.html', {'form': form})


@login_required
def trail_list(request):
    if request.method == 'POST':
        form = HeritageTrailForm(request.POST)
        if form.is_valid():
            trail = form.save(commit=False)
            trail.user = request.user
            trail.save()
            messages.success(request, f'Your trail "{trail.name}" has been created.')
            return redirect('trail_detail', trail_id=trail.pk)
        messages.error(request, 'Please give your trail a valid name.')
    else:
        form = HeritageTrailForm()

    trails = HeritageTrail.objects.filter(user=request.user).prefetch_related('stops')
    return render(request, 'trails.html', {'form': form, 'trails': trails})


@login_required
def trail_detail(request, trail_id):
    trail = get_object_or_404(
        HeritageTrail.objects.prefetch_related('stops__content_type'),
        pk=trail_id,
        user=request.user,
    )
    return render(request, 'trail_detail.html', {'trail': trail})


@login_required
@require_POST
def trail_add_item(request, item_type, item_id):
    model = TRAIL_ITEM_MODELS.get(item_type)
    if model is None:
        raise Http404
    item = get_object_or_404(model, pk=item_id)
    form = TrailAddForm(request.user, request.POST)
    if not form.is_valid():
        messages.error(request, 'Choose one of your trails and a valid day number.')
        return redirect(item.get_absolute_url())

    trail = form.cleaned_data['trail']
    day_number = form.cleaned_data['day_number']
    content_type = ContentType.objects.get_for_model(model)
    stop, created = TrailStop.objects.get_or_create(
        trail=trail,
        content_type=content_type,
        object_id=item.pk,
        defaults={
            'day_number': day_number,
            'position': next_trail_position(trail, day_number),
        },
    )
    if not created and stop.day_number != day_number:
        stop.day_number = day_number
        stop.position = next_trail_position(trail, day_number)
        stop.save(update_fields=['day_number', 'position'])
        trail.save()
        messages.success(request, f'{item} moved to Day {day_number} of "{trail.name}".')
    elif created:
        trail.save()
        messages.success(request, f'{item} added to "{trail.name}".')
    else:
        messages.info(request, f'{item} is already in "{trail.name}".')
    return redirect('trail_detail', trail_id=trail.pk)


@login_required
@require_POST
def trail_remove_stop(request, trail_id, stop_id):
    trail = get_object_or_404(HeritageTrail, pk=trail_id, user=request.user)
    stop = get_object_or_404(TrailStop, pk=stop_id, trail=trail)
    stop.delete()
    trail.save()
    messages.success(request, 'The stop was removed from your trail.')
    return redirect('trail_detail', trail_id=trail.pk)


# ------------------------------------------------------------------ quiz
def questions_in_order(ids):
    """Fetch QuizQuestion objects for the given ids, keeping the same order."""
    found = QuizQuestion.objects.in_bulk(ids)
    return [found[i] for i in ids if i in found]


def quiz(request):
    """
    GET  -> pick random questions, remember their ids in the session, show the form.
    POST -> check the answers, store the result in the session, redirect to the result page.
    """
    if request.method == 'POST':
        questions = questions_in_order(request.session.get('quiz_ids', []))
        if not questions:
            messages.warning(request, 'Your quiz session expired. Here is a new quiz.')
            return redirect('quiz')

        form = QuizForm(request.POST, questions=questions)
        if form.is_valid():
            answers = {str(q.pk): form.cleaned_data[f'q_{q.pk}'] for q in questions}
            score = sum(1 for q in questions if answers[str(q.pk)] == q.correct_option)
            request.session['quiz_result'] = {
                'ids': [q.pk for q in questions], 'answers': answers, 'score': score,
            }
            if score > request.session.get('quiz_best', 0):
                request.session['quiz_best'] = score
            return redirect('quiz_result')
        messages.error(request, 'Please answer all the questions before submitting.')
    else:
        questions = list(QuizQuestion.objects.order_by('?')[:QUIZ_LENGTH])
        request.session['quiz_ids'] = [q.pk for q in questions]
        form = QuizForm(questions=questions)

    return render(request, 'quiz.html', {'form': form, 'best_score': request.session.get('quiz_best')})


def quiz_result(request):
    result = request.session.get('quiz_result')
    if not result:
        messages.info(request, 'Take the quiz first to see your result.')
        return redirect('quiz')

    questions = questions_in_order(result['ids'])
    rows = []
    for q in questions:
        chosen = result['answers'].get(str(q.pk), '')
        rows.append({
            'question': q,
            'chosen_text': q.option_text(chosen),
            'correct_text': q.option_text(q.correct_option),
            'is_correct': chosen == q.correct_option,
        })

    total = len(questions)
    score = result['score']
    percent = round(score * 100 / total) if total else 0
    if percent >= 80:
        remark = 'Excellent! You are a true Heritage Explorer.'
    elif percent >= 50:
        remark = 'Good effort! Explore the website to learn more.'
    else:
        remark = 'Keep exploring! Every visit teaches something new.'

    context = {
        'rows': rows, 'score': score, 'total': total, 'percent': percent,
        'remark': remark, 'best_score': request.session.get('quiz_best', score),
    }
    return render(request, 'quiz_result.html', context)


# ------------------------------------------------------------------ search
def search(request):
    """Site-wide search across states, festivals, cultural items, food and monuments."""
    query = request.GET.get('q', '').strip()
    results = {}

    if query:
        results = {
            'states': State.objects.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
                | Q(traditions__icontains=query)
            ),
            'festivals': Festival.objects.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
                | Q(region__icontains=query)
            ),
            'cultural_items': CulturalItem.objects.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
                | Q(category__icontains=query)
            ),
            'foods': Food.objects.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            ),
            'monuments': Monument.objects.filter(
                Q(name__icontains=query) | Q(location__icontains=query)
                | Q(description__icontains=query)
            ),
        }

    total = sum(qs.count() for qs in results.values())
    return render(request, 'search.html', {'query': query, 'results': results, 'total': total})
