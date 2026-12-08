"""
routes/placeholder.py – Placeholder pages for out-of-scope features
(Sprints, Comments, Settings). Shows "Coming in a later milestone".
"""
from flask import Blueprint, render_template
from auth import login_required, roles_required

placeholder_bp = Blueprint("placeholder_bp", __name__)



@placeholder_bp.route("/comments")
@login_required
def comments():
    return render_template("placeholder.html", feature="Comments")
