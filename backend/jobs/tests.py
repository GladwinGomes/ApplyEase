from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from core.models import Skill

from .models import Company, Job, JobSkill, SavedJob

User = get_user_model()


class JobBoardViewsTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='applicant1',
            email='applicant1@example.com',
            password='TestPassword123!',
        )
        self.company = Company.objects.create(
            company_name='Acme Tech',
            website='https://acme.example.com',
            industry='Software',
        )
        self.python_skill = Skill.objects.create(skill_name='Python', category='language')
        self.django_skill = Skill.objects.create(skill_name='Django', category='framework')

        self.active_job = Job.objects.create(
            company=self.company,
            title='Backend Python Developer',
            description='Build REST APIs with Django and Python.',
            location='Mumbai',
            job_type='full-time',
            work_mode='hybrid',
            apply_url='https://acme.example.com/apply/1',
            status='active',
        )
        JobSkill.objects.create(job=self.active_job, skill=self.python_skill)
        JobSkill.objects.create(job=self.active_job, skill=self.django_skill)

        self.remote_job = Job.objects.create(
            company=self.company,
            title='Frontend Intern',
            description='Build responsive web interfaces.',
            location='Remote',
            job_type='internship',
            work_mode='remote',
            status='active',
        )
        self.closed_job = Job.objects.create(
            company=self.company,
            title='Closed Role',
            description='No longer hiring.',
            location='Pune',
            job_type='full-time',
            work_mode='on-site',
            status='closed',
        )

    def test_job_list_shows_only_active_jobs(self):
        response = self.client.get(reverse('jobs:job-list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Backend Python Developer')
        self.assertContains(response, 'Frontend Intern')
        self.assertNotContains(response, 'Closed Role')

    def test_job_list_search_and_filters(self):
        response = self.client.get(
            reverse('jobs:job-list'),
            {'search': 'Acme', 'work_mode': 'hybrid', 'skills': 'Python'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Backend Python Developer')
        self.assertNotContains(response, 'Frontend Intern')

    def test_job_detail_view(self):
        response = self.client.get(reverse('jobs:job-detail', args=[self.active_job.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Backend Python Developer')
        self.assertContains(response, 'Django')

    def test_save_and_unsave_job_views(self):
        self.client.force_login(self.user)

        save_resp = self.client.post(reverse('jobs:save-job', args=[self.active_job.pk]))
        self.assertEqual(save_resp.status_code, 302)
        self.assertTrue(SavedJob.objects.filter(user=self.user, job=self.active_job).exists())

        saved_list_resp = self.client.get(reverse('jobs:saved-jobs'))
        self.assertEqual(saved_list_resp.status_code, 200)
        self.assertContains(saved_list_resp, 'Backend Python Developer')

        unsave_resp = self.client.post(reverse('jobs:unsave-job', args=[self.active_job.pk]))
        self.assertEqual(unsave_resp.status_code, 302)
        self.assertFalse(SavedJob.objects.filter(user=self.user, job=self.active_job).exists())


class JobBoardAPITestCase(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.user = User.objects.create_user(
            username='apiuser',
            email='apiuser@example.com',
            password='TestPassword123!',
        )
        self.company = Company.objects.create(company_name='Beta Corp')
        self.job = Job.objects.create(
            company=self.company,
            title='Data Analyst',
            description='SQL and Python analytics.',
            location='Bangalore',
            job_type='full-time',
            work_mode='remote',
            status='active',
        )

    def test_api_requires_authentication(self):
        list_resp = self.api_client.get(reverse('jobs-api:api-job-list'))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)

        saved_resp = self.api_client.get(reverse('jobs-api:api-saved-jobs'))
        self.assertEqual(saved_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_api_list_detail_save_unsave(self):
        self.api_client.force_authenticate(user=self.user)

        list_resp = self.api_client.get(reverse('jobs-api:api-job-list'), {'work_mode': 'remote'})
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)

        detail_resp = self.api_client.get(reverse('jobs-api:api-job-detail', args=[self.job.pk]))
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['title'], 'Data Analyst')

        save_resp = self.api_client.post(reverse('jobs-api:api-save-job', args=[self.job.pk]))
        self.assertEqual(save_resp.status_code, status.HTTP_201_CREATED)

        saved_resp = self.api_client.get(reverse('jobs-api:api-saved-jobs'))
        self.assertEqual(saved_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(saved_resp.data['count'], 1)

        unsave_resp = self.api_client.delete(reverse('jobs-api:api-unsave-job', args=[self.job.pk]))
        self.assertEqual(unsave_resp.status_code, status.HTTP_204_NO_CONTENT)
