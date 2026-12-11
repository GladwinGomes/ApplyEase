from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Skill

from .filters import JobFilter
from .models import Job, SavedJob
from .serializers import JobDetailSerializer, JobListSerializer, SavedJobSerializer


# ---------------------------------------------------------------------------
# Web views
# ---------------------------------------------------------------------------


def job_list_view(request):
    base_qs = (
        Job.objects.filter(status='active')
        .select_related('company')
        .prefetch_related('job_skills__skill')
    )
    job_filter = JobFilter(request.GET, queryset=base_qs)
    filtered_qs = job_filter.qs

    paginator = Paginator(filtered_qs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    saved_job_ids = set()
    if request.user.is_authenticated:
        saved_job_ids = set(
            SavedJob.objects.filter(user=request.user).values_list('job_id', flat=True)
        )

    locations = (
        Job.objects.filter(status='active')
        .exclude(location__isnull=True)
        .exclude(location='')
        .values_list('location', flat=True)
        .distinct()
        .order_by('location')
    )
    all_skills = Skill.objects.all()

    context = {
        'page_obj': page_obj,
        'jobs': page_obj.object_list,
        'total_count': paginator.count,
        'saved_job_ids': saved_job_ids,
        'locations': locations,
        'all_skills': all_skills,
        'job_type_choices': Job.JOB_TYPE_CHOICES,
        'work_mode_choices': Job.WORK_MODE_CHOICES,
        'current_filters': {
            'search': request.GET.get('search', ''),
            'location': request.GET.get('location', ''),
            'job_type': request.GET.get('job_type', ''),
            'work_mode': request.GET.get('work_mode', ''),
            'skills': request.GET.get('skills', ''),
        },
        'saved_only': False,
    }
    return render(request, 'jobs/job_list.html', context)


def job_detail_view(request, pk):
    job = get_object_or_404(
        Job.objects.select_related('company').prefetch_related('job_skills__skill'),
        pk=pk,
    )
    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedJob.objects.filter(user=request.user, job=job).exists()
    return render(request, 'jobs/job_detail.html', {'job': job, 'is_saved': is_saved})


@login_required
def save_job_view(request, pk):
    job = get_object_or_404(Job, pk=pk)
    _, created = SavedJob.objects.get_or_create(user=request.user, job=job)
    if created:
        messages.success(request, f'Saved "{job.title}" to your bookmarks.')
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('jobs:job-detail', pk=pk)


@login_required
def unsave_job_view(request, pk):
    job = get_object_or_404(Job, pk=pk)
    deleted, _ = SavedJob.objects.filter(user=request.user, job=job).delete()
    if deleted:
        messages.info(request, f'Removed "{job.title}" from saved jobs.')
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('jobs:job-detail', pk=pk)


@login_required
def saved_jobs_view(request):
    saved_qs = (
        SavedJob.objects.filter(user=request.user)
        .select_related('job__company')
        .prefetch_related('job__job_skills__skill')
        .order_by('-saved_at')
    )
    paginator = Paginator(saved_qs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    jobs = [entry.job for entry in page_obj.object_list]
    saved_job_ids = {job.id for job in jobs}

    context = {
        'page_obj': page_obj,
        'jobs': jobs,
        'total_count': paginator.count,
        'saved_job_ids': saved_job_ids,
        'saved_only': True,
    }
    return render(request, 'jobs/job_list.html', context)


# ---------------------------------------------------------------------------
# API views
# ---------------------------------------------------------------------------


class JobListAPIView(generics.ListAPIView):
    queryset = (
        Job.objects.filter(status='active')
        .select_related('company')
        .prefetch_related('job_skills__skill')
    )
    serializer_class = JobListSerializer
    permission_classes = [AllowAny]
    filterset_class = JobFilter


class JobDetailAPIView(generics.RetrieveAPIView):
    queryset = Job.objects.select_related('company').prefetch_related('job_skills__skill')
    serializer_class = JobDetailSerializer
    permission_classes = [AllowAny]


class SaveJobAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        job = get_object_or_404(Job, pk=pk)
        saved_job, created = SavedJob.objects.get_or_create(user=request.user, job=job)
        serializer = SavedJobSerializer(saved_job)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class UnsaveJobAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        job = get_object_or_404(Job, pk=pk)
        SavedJob.objects.filter(user=request.user, job=job).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SavedJobListAPIView(generics.ListAPIView):
    serializer_class = SavedJobSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            SavedJob.objects.filter(user=self.request.user)
            .select_related('job__company')
            .order_by('-saved_at')
        )
