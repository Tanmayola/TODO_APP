from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy, reverse
from django.http import JsonResponse, HttpResponseRedirect
from django.db.models import Q, Count
from django.utils import timezone
from django.core.paginator import Paginator
from django.contrib.auth import login, authenticate
from django.contrib.auth.models import User
from datetime import datetime, timedelta
import json

from .forms import TodoForm, CategoryForm, TodoCommentForm, UserRegistrationForm, TodoFilterForm
from .models import Todo, Category, TodoComment

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created successfully!')
            return redirect('todo-dashboard')
    else:
        form = UserRegistrationForm()
    return render(request, 'mainapp/register.html', {'form': form})

@login_required
def dashboard(request):
    """Modern dashboard with statistics and quick actions"""
    user_todos = Todo.objects.filter(user=request.user)
    
    # Statistics
    total_todos = user_todos.count()
    completed_todos = user_todos.filter(status='completed').count()
    pending_todos = user_todos.filter(status='pending').count()
    overdue_todos = user_todos.filter(status__in=['pending', 'in_progress']).filter(due_date__lt=timezone.now()).count()
    
    # Recent todos
    recent_todos = user_todos.order_by('-created_at')[:5]
    
    # Upcoming deadlines
    upcoming_deadlines = user_todos.filter(
        due_date__gte=timezone.now(),
        status__in=['pending', 'in_progress']
    ).order_by('due_date')[:5]
    
    # Category distribution
    category_stats = Category.objects.annotate(
        todo_count=Count('todo', filter=Q(todo__user=request.user))
    ).filter(todo_count__gt=0)
    
    context = {
        'total_todos': total_todos,
        'completed_todos': completed_todos,
        'pending_todos': pending_todos,
        'overdue_todos': overdue_todos,
        'recent_todos': recent_todos,
        'upcoming_deadlines': upcoming_deadlines,
        'category_stats': category_stats,
        'completion_rate': (completed_todos / total_todos * 100) if total_todos > 0 else 0,
    }
    return render(request, 'mainapp/dashboard.html', context)

class TodoListView(LoginRequiredMixin, ListView):
    model = Todo
    template_name = 'mainapp/todo_list.html'
    context_object_name = 'todos'
    paginate_by = 10
    
    def get_queryset(self):
        queryset = Todo.objects.filter(user=self.request.user)
        
        # Apply filters
        form = TodoFilterForm(self.request.GET)
        if form.is_valid():
            search = form.cleaned_data.get('search')
            status = form.cleaned_data.get('status')
            priority = form.cleaned_data.get('priority')
            category = form.cleaned_data.get('category')
            is_important = form.cleaned_data.get('is_important')
            overdue_only = form.cleaned_data.get('overdue_only')
            
            if search:
                queryset = queryset.filter(
                    Q(title__icontains=search) | 
                    Q(description__icontains=search) |
                    Q(tags__icontains=search)
                )
            
            if status:
                queryset = queryset.filter(status=status)
            
            if priority:
                queryset = queryset.filter(priority=priority)
            
            if category:
                queryset = queryset.filter(category=category)
            
            if is_important:
                queryset = queryset.filter(is_important=True)
            
            if overdue_only:
                queryset = queryset.filter(
                    due_date__lt=timezone.now(),
                    status__in=['pending', 'in_progress']
                )
        
        return queryset.order_by('-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = TodoFilterForm(self.request.GET)
        context['categories'] = Category.objects.all()
        return context

class TodoDetailView(LoginRequiredMixin, DetailView):
    model = Todo
    template_name = 'mainapp/todo_detail.html'
    context_object_name = 'todo'
    
    def get_queryset(self):
        return Todo.objects.filter(user=self.request.user)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comment_form'] = TodoCommentForm()
        return context

class TodoCreateView(LoginRequiredMixin, CreateView):
    model = Todo
    form_class = TodoForm
    template_name = 'mainapp/todo_form.html'
    success_url = reverse_lazy('todo-list')
    
    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, 'Task created successfully!')
        return super().form_valid(form)

class TodoUpdateView(LoginRequiredMixin, UpdateView):
    model = Todo
    form_class = TodoForm
    template_name = 'mainapp/todo_form.html'
    
    def get_queryset(self):
        return Todo.objects.filter(user=self.request.user)
    
    def get_success_url(self):
        messages.success(self.request, 'Task updated successfully!')
        return reverse('todo-detail', kwargs={'pk': self.object.pk})

class TodoDeleteView(LoginRequiredMixin, DeleteView):
    model = Todo
    template_name = 'mainapp/todo_confirm_delete.html'
    success_url = reverse_lazy('todo-list')
    
    def get_queryset(self):
        return Todo.objects.filter(user=self.request.user)
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Task deleted successfully!')
        return super().delete(request, *args, **kwargs)

@login_required
def toggle_todo_status(request, pk):
    """AJAX endpoint to toggle todo status"""
    if request.method == 'POST':
        todo = get_object_or_404(Todo, pk=pk, user=request.user)
        if todo.status == 'completed':
            todo.status = 'pending'
            todo.completed_at = None
        else:
            todo.status = 'completed'
            todo.completed_at = timezone.now()
        todo.save()
        
        return JsonResponse({
            'status': 'success',
            'new_status': todo.status,
            'completed_at': todo.completed_at.isoformat() if todo.completed_at else None
        })
    return JsonResponse({'status': 'error'}, status=400)

@login_required
def add_comment(request, pk):
    """Add comment to todo"""
    if request.method == 'POST':
        todo = get_object_or_404(Todo, pk=pk, user=request.user)
        form = TodoCommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.todo = todo
            comment.user = request.user
            comment.save()
            messages.success(request, 'Comment added successfully!')
        else:
            messages.error(request, 'Error adding comment.')
    return redirect('todo-detail', pk=pk)

@login_required
def category_list(request):
    """Manage categories"""
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Category created successfully!')
            return redirect('category-list')
    else:
        form = CategoryForm()
    
    categories = Category.objects.all()
    return render(request, 'mainapp/category_list.html', {
        'categories': categories,
        'form': form
    })

@login_required
def quick_add_todo(request):
    """Quick add todo via AJAX"""
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        if title and len(title) >= 3:
            try:
                todo = Todo.objects.create(
                    title=title,
                    user=request.user,
                    status='pending'
                )
                return JsonResponse({
                    'status': 'success',
                    'todo_id': str(todo.id),
                    'title': todo.title,
                    'message': 'Task added successfully!'
                })
            except Exception as e:
                return JsonResponse({
                    'status': 'error',
                    'message': 'Error creating task. Please try again.'
                }, status=500)
        else:
            return JsonResponse({
                'status': 'error',
                'message': 'Task title must be at least 3 characters long.'
            }, status=400)
    return JsonResponse({
        'status': 'error',
        'message': 'Invalid request method.'
    }, status=405)

@login_required
def todo_statistics(request):
    """API endpoint for todo statistics"""
    user_todos = Todo.objects.filter(user=request.user)
    
    # Status distribution
    status_stats = user_todos.values('status').annotate(count=Count('id'))
    
    # Priority distribution
    priority_stats = user_todos.values('priority').annotate(count=Count('id'))
    
    # Category distribution
    category_stats = user_todos.values('category__name').annotate(count=Count('id'))
    
    # Weekly completion trend
    end_date = timezone.now()
    start_date = end_date - timedelta(days=30)
    weekly_completions = user_todos.filter(
        completed_at__range=(start_date, end_date)
    ).extra(
        select={'week': "EXTRACT(week FROM completed_at)"}
    ).values('week').annotate(count=Count('id'))
    
    return JsonResponse({
        'status_stats': list(status_stats),
        'priority_stats': list(priority_stats),
        'category_stats': list(category_stats),
        'weekly_completions': list(weekly_completions)
    })

# Legacy view for backward compatibility
def index(request):
    """Legacy index view - redirects to dashboard"""
    if request.user.is_authenticated:
        return redirect('todo-dashboard')
    else:
        return redirect('register')

def remove(request, item_id):
    """Legacy remove view for backward compatibility"""
    if request.user.is_authenticated:
        try:
            todo = Todo.objects.get(id=item_id, user=request.user)
            todo.delete()
            messages.success(request, 'Task deleted successfully!')
        except Todo.DoesNotExist:
            messages.error(request, 'Task not found!')
    return redirect('todo-mainapp')