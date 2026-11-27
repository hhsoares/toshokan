from functools import wraps

from flask import abort, current_app, redirect, session, url_for


def admin_required(view):
    @wraps(view)
    def guarded(*args, **kwargs):
        user = session.get("user")
        if not user:
            return redirect(url_for("login"))
        if user.get("is_librarian") is not True or not user.get("email"):
            abort(403)
        account = current_app.mongo.db.users.find_one(
            {"email": user["email"]}, {"is_librarian": 1, "suspended": 1}
        )
        if not account or account.get("is_librarian") is not True or account.get("suspended"):
            abort(403)
        return view(*args, **kwargs)

    return guarded
