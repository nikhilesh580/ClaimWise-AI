from functools import wraps
from flask import abort, redirect, url_for
from flask_login import current_user

def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("admin.login"))
        if current_user.role != "ADMIN":
            abort(403)
        return view_function(*args, **kwargs)
    return wrapped_view
