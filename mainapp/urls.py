
from django.contrib import admin
from django.urls import path
from mainapp import views
 
urlpatterns = [
    # Legacy URLs for backward compatibility
    path('', views.index, name="todo-mainapp"),
    path('del/<str:item_id>', views.remove, name="del"),
    
    # Modern URLs
    path('register/', views.register, name='register'),
    path('dashboard/', views.dashboard, name='todo-dashboard'),
    
    # Todo CRUD
    path('todos/', views.TodoListView.as_view(), name='todo-list'),
    path('todos/create/', views.TodoCreateView.as_view(), name='todo-create'),
    path('todos/<uuid:pk>/', views.TodoDetailView.as_view(), name='todo-detail'),
    path('todos/<uuid:pk>/edit/', views.TodoUpdateView.as_view(), name='todo-update'),
    path('todos/<uuid:pk>/delete/', views.TodoDeleteView.as_view(), name='todo-delete'),
    
    # AJAX endpoints
    path('todos/<uuid:pk>/toggle/', views.toggle_todo_status, name='todo-toggle'),
    path('todos/<uuid:pk>/comment/', views.add_comment, name='todo-comment'),
    path('todos/quick-add/', views.quick_add_todo, name='todo-quick-add'),
    path('todos/statistics/', views.todo_statistics, name='todo-statistics'),
    
    # Categories
    path('categories/', views.category_list, name='category-list'),
]