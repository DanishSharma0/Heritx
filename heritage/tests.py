"""
Automated tests for Bharat Heritage Hub.
Run them with:   python manage.py test heritage
"""
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import (
    Contribution, CulturalItem, Festival, Food, HeritageTrail, Monument, QuizQuestion,
    Review, State, Suggestion, TrailStop,
)

User = get_user_model()


class HeritageSiteTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.state = State.objects.create(
            name='Kerala', capital='Thiruvananthapuram', region='South',
            description="God's Own Country", famous_food='Appam, Sadya',
            famous_festivals='Onam, Vishu', traditions='Kathakali, Kalaripayattu',
        )
        cls.festival = Festival.objects.create(
            name='Onam', state=cls.state, region='Kerala', month='August',
            description='Harvest festival', cultural_significance='King Mahabali',
        )
        cls.item = CulturalItem.objects.create(name='Kathakali', category='Dance', state=cls.state, description='Dance-drama')
        cls.food = Food.objects.create(name='Appam', state=cls.state, description='Rice pancake')
        cls.monument = Monument.objects.create(name='Hampi', location='Karnataka', description='Ruins', is_unesco_site=True)
        Monument.objects.create(name='India Gate', location='New Delhi', description='War memorial')
        for i in range(6):
            QuizQuestion.objects.create(
                question=f'Question {i}?', category='States',
                option_a='a', option_b='b', option_c='c', option_d='d', correct_option='A',
            )

    # ---------- pages ----------
    def test_list_pages_load(self):
        for name in ['home', 'about', 'india_map', 'state_list', 'festival_list', 'art_list',
                     'food_list', 'monument_list', 'contact', 'search', 'quiz']:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, msg=name)

    def test_homepage_renders_portal_and_existing_home_content(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'data-portal-intro')
        self.assertContains(response, 'mask-type="luminance"')
        self.assertContains(response, "Discover India's")

    @override_settings(PORTAL_INTRO_MODE='disabled')
    def test_homepage_portal_can_be_disabled(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.context['portal_intro_mode'], 'disabled')

    def test_homepage_shows_tawang_featured_journey(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'featured-journey.jpg')
        self.assertContains(response, 'Tawang Festival')

    def test_detail_pages_load(self):
        self.assertContains(self.client.get(self.state.get_absolute_url()), 'Kerala')
        self.assertContains(self.client.get(self.festival.get_absolute_url()), 'Onam')
        self.assertContains(self.client.get(self.monument.get_absolute_url()), 'Hampi')
        self.assertContains(self.client.get(self.item.get_absolute_url()), 'Kathakali')
        self.assertContains(self.client.get(self.food.get_absolute_url()), 'Appam')

    def test_state_header_uses_its_own_photo_as_background(self):
        self.state.image = 'states/kerala.jpg'
        self.state.save(update_fields=['image'])
        response = self.client.get(self.state.get_absolute_url())
        self.assertContains(response, 'page-header--state')
        self.assertContains(response, 'page-header-image')

    def test_invalid_id_returns_404(self):
        for name in ['state_detail', 'festival_detail', 'monument_detail', 'culture_detail', 'food_detail']:
            self.assertEqual(self.client.get(reverse(name, args=[999])).status_code, 404, msg=name)

    def test_view_counter_increases(self):
        self.client.get(self.monument.get_absolute_url())
        self.client.get(self.monument.get_absolute_url())
        self.monument.refresh_from_db()
        self.assertEqual(self.monument.views, 2)

    def test_search_and_filters(self):
        self.assertContains(self.client.get(reverse('search'), {'q': 'kathak'}), 'Kathakali')
        self.assertContains(self.client.get(reverse('festival_list'), {'q': 'Kerala'}), 'Onam')
        response = self.client.get(reverse('monument_list'), {'unesco': '1'})
        self.assertContains(response, 'Hampi')
        self.assertNotContains(response, 'India Gate')

    def test_pagination(self):
        for i in range(10):
            State.objects.create(name=f'Test State {i}', description='d', famous_food='f',
                                 famous_festivals='f', traditions='t')
        response = self.client.get(reverse('state_list'))
        self.assertEqual(len(response.context['page_obj']), 9)      # 9 per page
        response = self.client.get(reverse('state_list'), {'page': 2})
        self.assertEqual(response.context['page_obj'].number, 2)

    # ---------- suggestions ----------
    def test_valid_suggestion_is_saved(self):
        response = self.client.post(reverse('contact'), {
            'name': 'Asha', 'email': 'asha@example.com',
            'subject': 'Folk songs', 'message': 'Please record village folk songs.',
        }, follow=True)
        self.assertRedirects(response, reverse('contact'))
        self.assertEqual(Suggestion.objects.count(), 1)
        self.assertContains(response, 'Thank you, Asha')

    def test_invalid_suggestion_shows_errors(self):
        response = self.client.post(reverse('contact'), {
            'name': 'A', 'email': 'not-an-email', 'subject': '', 'message': 'short',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Suggestion.objects.count(), 0)
        self.assertContains(response, 'Please correct the errors')

    # ---------- reviews ----------
    def test_review_needs_approval(self):
        url = self.festival.get_absolute_url()
        response = self.client.post(url, {'name': 'Ravi', 'rating': 5, 'comment': 'A wonderful harvest festival.'}, follow=True)
        self.assertRedirects(response, url)
        review = Review.objects.get()
        self.assertEqual(review.festival, self.festival)
        self.assertNotContains(response, 'A wonderful harvest festival.')   # hidden until approved
        review.is_approved = True
        review.save()
        self.assertContains(self.client.get(url), 'A wonderful harvest festival.')

    def test_invalid_review_rejected(self):
        self.client.post(self.monument.get_absolute_url(), {'name': 'R', 'rating': 9, 'comment': 'bad'})
        self.assertEqual(Review.objects.count(), 0)

    def test_review_constraint(self):
        # A review linked to neither a festival nor a monument breaks the CHECK constraint
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(name='X', rating=3, comment='No item linked here')

    # ---------- quiz ----------
    def test_quiz_flow(self):
        self.client.get(reverse('quiz'))
        ids = self.client.session['quiz_ids']
        self.assertEqual(len(ids), 5)
        answers = {f'q_{pk}': 'A' for pk in ids}                 # all correct
        response = self.client.post(reverse('quiz'), answers, follow=True)
        self.assertRedirects(response, reverse('quiz_result'))
        self.assertEqual(response.context['score'], 5)

    def test_quiz_requires_all_answers(self):
        self.client.get(reverse('quiz'))
        response = self.client.post(reverse('quiz'), {})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please answer all the questions')

    def test_quiz_result_without_quiz_redirects(self):
        response = self.client.get(reverse('quiz_result'))
        self.assertRedirects(response, reverse('quiz'))


class MapAndChatbotTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.kerala = State.objects.create(
            name='Kerala', state_type='State', capital='Thiruvananthapuram', region='South',
            description="God's Own Country", famous_food='Appam, Sadya', famous_festivals='Onam, Vishu',
            traditions='Kathakali', dance_forms='Kathakali, Mohiniyattam', art_forms='Mural painting',
            attractions='Munnar, Alappuzha Backwaters', history='Home of the Chera dynasty.',
        )
        Festival.objects.create(name='Onam', state=cls.kerala, region='Kerala', month='August',
                                description='Harvest festival', cultural_significance='King Mahabali')
        Monument.objects.create(name='Red Fort', location='Old Delhi, Delhi', description='Mughal fort',
                                built_by='Shah Jahan', period='1639 - 1648', is_unesco_site=True)

    def test_slug_is_created_automatically(self):
        self.assertEqual(self.kerala.slug, 'kerala')

    def test_state_api_returns_database_data(self):
        response = self.client.get(reverse('state_api', args=['kerala']))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['name'], 'Kerala')
        self.assertEqual(data['capital'], 'Thiruvananthapuram')
        self.assertEqual(data['festivals'], ['Onam', 'Vishu'])
        self.assertEqual(data['dance'], ['Kathakali', 'Mohiniyattam'])
        self.assertEqual(data['records']['festivals'][0]['name'], 'Onam')
        self.assertEqual(data['url'], self.kerala.get_absolute_url())

    def test_state_api_unknown_state(self):
        response = self.client.get(reverse('state_api', args=['atlantis']))
        self.assertEqual(response.status_code, 404)
        self.assertIn('error', response.json())

    def test_map_page_lists_states(self):
        response = self.client.get(reverse('india_map'))
        self.assertContains(response, 'data-slug="kerala"')

    def test_chatbot_answers_from_database(self):
        response = self.client.post(reverse('chatbot_api'), data='{"message": "What is the capital of Kerala?"}',
                                    content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Thiruvananthapuram', response.json()['reply'])
        reply = self.client.post(reverse('chatbot_api'), data='{"message": "Who built the Red Fort?"}',
                                 content_type='application/json').json()['reply']
        self.assertIn('Shah Jahan', reply)

    def test_chatbot_does_not_guess(self):
        reply = self.client.post(reverse('chatbot_api'), data='{"message": "Tell me about the Eiffel Tower"}',
                                 content_type='application/json').json()['reply']
        self.assertIn("couldn't find", reply)

    def test_chatbot_requires_post_and_csrf(self):
        self.assertEqual(self.client.get(reverse('chatbot_api')).status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        response = strict.post(reverse('chatbot_api'), data='{"message": "hi"}', content_type='application/json')
        self.assertEqual(response.status_code, 403)

    def test_chatbot_bad_json(self):
        response = self.client.post(reverse('chatbot_api'), data='not json', content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_missing_image_falls_back_to_placeholder(self):
        from heritage.templatetags.heritage_extras import photo_url
        self.kerala.image = 'states/does-not-exist.jpg'
        self.assertIn('placeholder.jpg', photo_url(self.kerala))

    def test_bundled_media_is_collectable_and_uses_static_url(self):
        import os
        from django.conf import settings
        from django.contrib.staticfiles import finders
        from heritage.templatetags.heritage_extras import photo_url

        self.kerala.image = 'states/kerala.jpg'
        self.assertTrue(finders.find(os.path.join('media', 'states', 'kerala.jpg')))
        self.assertEqual(photo_url(self.kerala), '/static/media/states/kerala.jpg')
        self.assertEqual(settings.MEDIA_URL, '/static/media/')


class TrailContributionAndVisitorTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(username='trailuser', password='Heritage@2026x')
        self.other_user = User.objects.create_user(username='otheruser', password='Heritage@2026x')
        self.state = State.objects.create(
            name='Rajasthan', description='Desert heritage',
            famous_food='Dal Baati', famous_festivals='Gangaur', traditions='Folk music',
        )
        self.monument = Monument.objects.create(
            name='Hawa Mahal', location='Jaipur, Rajasthan', state=self.state,
            description='Palace of Winds', latitude='26.9239', longitude='75.8267',
            visiting_hours='9 AM to 5 PM', entry_fee='Check current rates',
            accessibility_info='Step-free entrance at the east gate.',
        )

    def test_trails_require_login_and_are_private(self):
        response = self.client.get(reverse('trail_list'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('trail_list')}")

        trail = HeritageTrail.objects.create(user=self.user, name='Jaipur weekend')
        self.client.login(username='otheruser', password='Heritage@2026x')
        self.assertEqual(
            self.client.get(reverse('trail_detail', args=[trail.pk])).status_code,
            404,
        )

    def test_trail_add_is_unique_and_can_move_between_days(self):
        self.client.login(username='trailuser', password='Heritage@2026x')
        trail = HeritageTrail.objects.create(user=self.user, name='Jaipur weekend')
        url = reverse('trail_add_item', args=['monument', self.monument.pk])

        response = self.client.post(url, {'trail': trail.pk, 'day_number': 2})
        self.assertRedirects(response, reverse('trail_detail', args=[trail.pk]))
        stop = TrailStop.objects.get(trail=trail)
        self.assertEqual(stop.content_object, self.monument)
        self.assertEqual(stop.day_number, 2)

        self.client.post(url, {'trail': trail.pk, 'day_number': 3})
        self.assertEqual(TrailStop.objects.filter(trail=trail).count(), 1)
        stop.refresh_from_db()
        self.assertEqual(stop.day_number, 3)

    def test_create_trail_and_add_from_monument_page(self):
        self.client.login(username='trailuser', password='Heritage@2026x')
        response = self.client.post(reverse('trail_list'), {'name': 'Jaipur weekend'})
        trail = HeritageTrail.objects.get(user=self.user)
        self.assertRedirects(response, reverse('trail_detail', args=[trail.pk]))

        detail = self.client.get(self.monument.get_absolute_url())
        self.assertContains(detail, 'Add to itinerary')
        self.assertContains(detail, 'Jaipur weekend')

        self.client.post(
            reverse('trail_add_item', args=['monument', self.monument.pk]),
            {'trail': trail.pk, 'day_number': 1},
        )
        response = self.client.get(reverse('trail_detail', args=[trail.pk]))
        self.assertContains(response, 'Day 1')
        self.assertContains(response, 'Hawa Mahal')

    def test_trail_add_rejects_another_users_trail(self):
        self.client.login(username='trailuser', password='Heritage@2026x')
        private_trail = HeritageTrail.objects.create(user=self.other_user, name='Private')
        response = self.client.post(
            reverse('trail_add_item', args=['monument', self.monument.pk]),
            {'trail': private_trail.pk, 'day_number': 1},
        )
        self.assertRedirects(response, self.monument.get_absolute_url())
        self.assertFalse(TrailStop.objects.exists())

    def test_trail_stop_can_be_removed(self):
        trail = HeritageTrail.objects.create(user=self.user, name='Jaipur weekend')
        stop = TrailStop.objects.create(
            trail=trail,
            content_object=self.monument,
            day_number=1,
        )
        self.client.login(username='trailuser', password='Heritage@2026x')
        response = self.client.post(
            reverse('trail_remove_stop', args=[trail.pk, stop.pk]),
            follow=True,
        )
        self.assertRedirects(response, reverse('trail_detail', args=[trail.pk]))
        self.assertFalse(TrailStop.objects.exists())

    def test_community_contribution_waits_for_editorial_review(self):
        response = self.client.post(reverse('contribution_submit'), {
            'name': 'Asha',
            'email': 'asha@example.com',
            'target_type': 'monument',
            'target_name': 'Hawa Mahal',
            'contribution_type': 'correction',
            'field_name': 'Opening hours',
            'suggested_content': 'The eastern entrance opens at nine in the morning.',
            'source_url': 'https://example.com/hawa-mahal',
        })
        self.assertRedirects(response, reverse('contribution_submit'))
        contribution = Contribution.objects.get()
        self.assertEqual(contribution.status, 'pending')
        self.assertIsNone(contribution.user)

    def test_logged_in_contributions_are_visible_in_profile(self):
        self.client.login(username='trailuser', password='Heritage@2026x')
        self.client.post(reverse('contribution_submit'), {
            'name': 'Trail User',
            'email': 'trailuser@example.com',
            'target_type': 'monument',
            'target_name': 'Hawa Mahal',
            'contribution_type': 'local_story',
            'field_name': '',
            'suggested_content': 'Local guides tell this story during evening walks.',
            'source_url': '',
        })
        contribution = Contribution.objects.get()
        self.assertEqual(contribution.user, self.user)
        self.assertContains(self.client.get(reverse('profile')), 'Pending review')

    def test_detail_pages_show_visitor_and_festival_date_guidance(self):
        response = self.client.get(self.monument.get_absolute_url())
        self.assertContains(response, '9 AM to 5 PM')
        self.assertContains(response, 'Step-free entrance at the east gate.')
        self.assertContains(response, 'Open directions')

        festival = Festival.objects.create(
            name='Gangaur', state=self.state, region='Rajasthan', month='March or April',
            date_guidance='Exact dates vary each year; confirm before travelling.',
            description='Spring festival', cultural_significance='Celebrates local traditions',
        )
        self.assertContains(
            self.client.get(festival.get_absolute_url()),
            'Exact dates vary each year',
        )


class UserProvidedPhotoTests(TestCase):

    def test_user_provided_photo_credit_does_not_claim_wikimedia(self):
        from .photos import credit_line

        self.assertEqual(
            credit_line({'source': 'user'}),
            'Photo: User-provided image; licence not specified',
        )
