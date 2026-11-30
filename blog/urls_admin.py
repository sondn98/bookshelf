from django.urls import path

from blog import views_admin as v

urlpatterns = [
    path("login/", v.login_view, name="admin_login"),
    path("logout/", v.logout_view, name="admin_logout"),
    path("", v.post_list, name="admin_post_list"),
    path("posts/new/", v.post_new, name="admin_post_new"),
    path("posts/<int:post_id>/edit/", v.post_edit, name="admin_post_edit"),
    path("posts/<int:post_id>/publish/", v.post_publish, name="admin_post_publish"),
    path("posts/<int:post_id>/unpublish/", v.post_unpublish, name="admin_post_unpublish"),
    path("posts/<int:post_id>/delete/", v.post_delete, name="admin_post_delete"),
    path("media/", v.media_upload, name="admin_media_upload"),
    path("sections/", v.section_list, name="admin_section_list"),
    path("sections/new/", v.section_new, name="admin_section_new"),
    path("sections/<int:section_id>/edit/", v.section_edit, name="admin_section_edit"),
    path("sections/<int:section_id>/move/", v.section_move, name="admin_section_move"),
    path("sections/<int:section_id>/delete/", v.section_delete, name="admin_section_delete"),
    path("import/", v.import_view, name="admin_import"),
]
