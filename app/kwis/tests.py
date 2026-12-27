import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from kwis.models import Quiz, Team, Round, Answer


# Create your tests here.
class KwisModelsTestCase(TestCase):
    def setUp(self):
        # Set up initial data for tests
        self.team1 = Team.objects.create(team_name="Team A")
        self.team2 = Team.objects.create(team_name="Team B")
        self.round1 = Round.objects.create(round_name="Round 1", max_score=100)
        self.round2 = Round.objects.create(round_name="Round 2", max_score=150)

    def test_team_creation(self):
        team = Team.objects.get(team_name="Team A")
        self.assertEqual(team.team_name, "Team A")

    def test_round_creation(self):
        rnd = Round.objects.get(round_name="Round 1")
        self.assertEqual(rnd.max_score, 100)

    def test_answer_creation(self):
        answer = Answer.objects.create(team=self.team1, rnd=self.round1, score=85)
        self.assertEqual(answer.score, 85)
        self.assertEqual(answer.team.team_name, "Team A")
        self.assertEqual(answer.rnd.round_name, "Round 1")

    def test_unique_team_round_answer_constraint(self):
        Answer.objects.create(team=self.team1, rnd=self.round1, score=90)
        with self.assertRaises(Exception):
            # Attempting to create a second answer for the same team and round should raise an error
            Answer.objects.create(team=self.team1, rnd=self.round1, score=95)


class RootRedirectAndNavigationTestCase(TestCase):
    def setUp(self):
        self.quiz = Quiz.objects.create(name="Test Quiz")
        self.team = Team.objects.create(team_name="Team A")
        self.rnd = Round.objects.create(round_name="Round 1", max_score=100)
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="jury",
            password="jury-password",
        )
        self.staff = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin-password",
        )

    def test_url_names_resolve_without_collision(self):
        self.assertEqual(reverse('home'), '/')
        self.assertEqual(reverse('index'), '/kwis/')
        self.assertEqual(reverse('ranking'), '/kwis/ranking/')
        self.assertEqual(reverse('login'), '/accounts/login/')

    def test_anonymous_root_renders_ranking(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'ranking.html')
        self.assertContains(response, 'Test Quiz')
        self.assertContains(response, 'uk-container uk-container-small')
        self.assertContains(response, f'href="{reverse("index")}"')
        self.assertContains(response, f'href="{reverse("login")}"')
        self.assertNotContains(response, f'href="{reverse("ranking")}"')

    def test_logged_in_users_redirect_from_root_to_index(self):
        for account in (self.user, self.staff):
            with self.subTest(username=account.username):
                self.client.force_login(account)
                response = self.client.get(reverse('home'))
                self.assertRedirects(response, reverse('index'))
                followed = self.client.get(reverse('home'), follow=True)
                self.assertEqual(followed.status_code, 200)
                self.assertTemplateUsed(followed, 'index.html')
                self.client.logout()

    def test_logged_in_users_can_view_ranking_without_redirect(self):
        for account in (self.user, self.staff):
            with self.subTest(username=account.username):
                self.client.force_login(account)
                response = self.client.get(reverse('ranking'))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'ranking.html')
                self.assertContains(response, 'Test Quiz')
                self.assertContains(response, 'uk-container uk-container-small')
                self.assertContains(response, f'href="{reverse("index")}"')
                self.assertNotContains(response, f'href="{reverse("ranking")}"')
                if account.is_staff:
                    self.assertContains(response, f'href="{reverse("admin:index")}"')
                    self.assertNotContains(response, f'href="{reverse("login")}"')
                else:
                    self.assertNotContains(response, f'href="{reverse("admin:index")}"')
                    self.assertNotContains(response, f'href="{reverse("login")}"')
                self.client.logout()

    def test_index_navigation_links(self):
        # Anonymous visitor
        anon_response = self.client.get(reverse('index'))
        self.assertEqual(anon_response.status_code, 200)
        self.assertContains(anon_response, 'uk-container uk-margin-top uk-margin-bottom')
        self.assertContains(anon_response, f'href="{reverse("ranking")}"')
        self.assertContains(anon_response, f'href="{reverse("login")}"')
        self.assertNotContains(anon_response, f'href="{reverse("index")}"')
        self.assertNotContains(anon_response, f'href="{reverse("admin:index")}"')

        # Regular logged-in jury user
        self.client.force_login(self.user)
        user_response = self.client.get(reverse('index'))
        self.assertEqual(user_response.status_code, 200)
        self.assertContains(user_response, f'href="{reverse("ranking")}"')
        self.assertNotContains(user_response, f'href="{reverse("login")}"')
        self.assertNotContains(user_response, f'href="{reverse("admin:index")}"')
        self.assertNotContains(user_response, f'href="{reverse("index")}"')
        self.client.logout()

        # Staff user sees Admin link and can access /admin/
        self.client.force_login(self.staff)
        staff_response = self.client.get(reverse('index'))
        self.assertEqual(staff_response.status_code, 200)
        self.assertContains(staff_response, f'href="{reverse("ranking")}"')
        self.assertContains(staff_response, f'href="{reverse("admin:index")}"')
        self.assertNotContains(staff_response, f'href="{reverse("login")}"')
        self.assertNotContains(staff_response, f'href="{reverse("index")}"')
        admin_response = self.client.get(reverse('admin:index'))
        self.assertEqual(admin_response.status_code, 200)

    def _footer_links_text(self, response):
        html = response.content.decode()
        match = re.search(
            r'<div class="uk-float-left">(.*?)</div>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "Footer navigation container not found")
        text_only = re.sub(r'<[^>]+>', '', match.group(1))
        return re.sub(r'\s+', ' ', text_only).strip()

    def test_footer_links_formatting_across_pages_and_roles(self):
        home_url = reverse('home')
        index_url = reverse('index')
        ranking_url = reverse('ranking')
        rnd_url = reverse('rnd_detail', args=(self.rnd.id,))
        team_url = reverse('team_detail', args=(self.team.id,))
        login_url = reverse('login')
        admin_url = reverse('admin:index')

        # Anonymous user across all 5 pages
        anon_cases = [
            (home_url, 'Links: Index, Login', (index_url, login_url), (ranking_url, admin_url)),
            (index_url, 'Links: Ranking, Login', (ranking_url, login_url), (index_url, admin_url)),
            (ranking_url, 'Links: Index, Login', (index_url, login_url), (ranking_url, admin_url)),
        ]
        for url, expected_text, present_hrefs, absent_hrefs in anon_cases:
            with self.subTest(role='anonymous', url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self._footer_links_text(response), expected_text)
                for href in present_hrefs:
                    self.assertContains(response, f'href="{href}"')
                for href in absent_hrefs:
                    self.assertNotContains(response, f'href="{href}"')
        for protected_url in (rnd_url, team_url):
            with self.subTest(role='anonymous', url=protected_url):
                response = self.client.get(protected_url)
                self.assertRedirects(response, f'{login_url}?next={protected_url}')

        # Regular logged-in (non-staff) user across all 5 pages
        self.client.force_login(self.user)
        user_cases = [
            (home_url, True, 'Links: Ranking', (ranking_url,), (index_url, login_url, admin_url)),
            (index_url, False, 'Links: Ranking', (ranking_url,), (index_url, login_url, admin_url)),
            (ranking_url, False, 'Links: Index', (index_url,), (ranking_url, login_url, admin_url)),
            (rnd_url, False, 'Links: Index, Ranking', (index_url, ranking_url), (login_url, admin_url)),
            (team_url, False, 'Links: Index, Ranking', (index_url, ranking_url), (login_url, admin_url)),
        ]
        for url, follow, expected_text, present_hrefs, absent_hrefs in user_cases:
            with self.subTest(role='user', url=url):
                response = self.client.get(url, follow=follow)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self._footer_links_text(response), expected_text)
                for href in present_hrefs:
                    self.assertContains(response, f'href="{href}"')
                for href in absent_hrefs:
                    self.assertNotContains(response, f'href="{href}"')
        self.client.logout()

        # Staff user across all 5 pages
        self.client.force_login(self.staff)
        staff_cases = [
            (home_url, True, 'Links: Ranking, Admin', (ranking_url, admin_url), (index_url, login_url)),
            (index_url, False, 'Links: Ranking, Admin', (ranking_url, admin_url), (index_url, login_url)),
            (ranking_url, False, 'Links: Index, Admin', (index_url, admin_url), (ranking_url, login_url)),
            (rnd_url, False, 'Links: Index, Ranking, Admin', (index_url, ranking_url, admin_url), (login_url,)),
            (team_url, False, 'Links: Index, Ranking, Admin', (index_url, ranking_url, admin_url), (login_url,)),
        ]
        for url, follow, expected_text, present_hrefs, absent_hrefs in staff_cases:
            with self.subTest(role='staff', url=url):
                response = self.client.get(url, follow=follow)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self._footer_links_text(response), expected_text)
                for href in present_hrefs:
                    self.assertContains(response, f'href="{href}"')
                for href in absent_hrefs:
                    self.assertNotContains(response, f'href="{href}"')
        self.client.logout()

    def test_login_redirects_to_index_without_next(self):
        credentials = [
            ('jury', 'jury-password'),
            ('admin', 'admin-password'),
        ]
        for username, password in credentials:
            with self.subTest(username=username):
                login_page = self.client.get(reverse('login'))
                self.assertEqual(login_page.status_code, 200)
                response = self.client.post(
                    reverse('login'),
                    {'username': username, 'password': password},
                )
                self.assertRedirects(response, reverse('index'))
                self.client.logout()

    def test_login_respects_valid_next_parameter(self):
        next_url = reverse('rnd_detail', args=(self.rnd.id,))
        response = self.client.post(
            f"{reverse('login')}?next={next_url}",
            {'username': 'jury', 'password': 'jury-password'},
        )
        self.assertRedirects(response, next_url)

    def test_login_ignores_unsafe_next_parameter(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': 'jury',
                'password': 'jury-password',
                'next': 'https://example.com/evil',
            },
        )
        self.assertRedirects(response, reverse('index'))
