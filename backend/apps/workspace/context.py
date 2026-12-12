from apps.academics.selectors import principal_schools, visible_classes


def navigation(request):
    if not request.user.is_authenticated:
        return {}
    return {
        "show_user_management": principal_schools(request.user).exists(),
        "show_student_management": visible_classes(request.user, roster=True).exists(),
    }
