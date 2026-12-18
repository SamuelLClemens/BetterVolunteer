"""The posting form in steps (BV2-2): five steps in one form, folded lists with a count, a list of problems after a refused post that keeps what was typed, and no required first role."""

from apps.events.models import Event

from .conftest import manage_url
from .test_manage import payload


def test_the_new_form_has_five_steps_in_one_form(client, org, owner):
    client.force_login(owner)
    html = client.get(manage_url("new", org)).content.decode()
    assert html.count("data-step=") == 5 and html.count('<form class="form post-form"') == 1
    for key in ("about", "when", "where", "people", "role"):
        assert f'data-step="{key}"' in html
    assert 'aria-current="step"' in html and "data-progress" in html
    assert 'name="starts_at"' in html and 'name="role-name"' in html  # every field is in the page


def test_lists_are_folded_and_show_their_count(client, org, owner):
    client.force_login(owner)
    html = client.get(manage_url("new", org)).content.decode()
    assert html.count("data-fold") >= 3  # causes, skills needed, nice to have
    assert "None selected" in html and "Selected: " not in html.split("None selected", 1)[0]


def test_a_chosen_cause_is_counted_after_a_refused_post(client, org, owner):
    client.force_login(owner)
    response = client.post(manage_url("new", org), payload(starts_at="", causes=["food", "arts"]))
    html = response.content.decode()
    assert response.status_code == 200 and not Event.objects.exists()
    assert "Selected: 2" in html
    assert 'id="problems"' in html and 'value="Pantry shift"' in html  # nothing typed is lost


def test_the_problem_list_names_each_field_and_skips_an_unused_role(client, org, owner):
    client.force_login(owner)
    html = client.post(
        manage_url("new", org), payload(starts_at="", **{"role-name": ""})
    ).content.decode()
    assert 'href="#id_starts_at" data-problem' in html
    assert (
        "data-problem>Role<" not in html
        and "id_role-name" not in html.split('id="problems"', 1)[1].split("</div>", 1)[0]
    )


def test_the_first_role_is_not_a_required_field(client, org, owner):
    client.force_login(owner)
    html = client.get(manage_url("new", org)).content.decode()
    assert 'name="role-name"' in html and 'name="role-name" required' not in html.replace("\n", " ")
    assert client.post(manage_url("new", org), payload()).status_code == 302


def test_editing_a_day_keeps_every_field_without_steps(client, org, owner, day):
    client.force_login(owner)
    html = client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    assert "data-steps" not in html and 'name="title"' in html and 'name="starts_at"' in html


def test_the_step_and_count_words_are_translated(client, org, owner):
    client.force_login(owner)
    url = manage_url("new", org).replace("/en/", "/he/")
    html = client.get(url).content.decode()
    assert 'data-fmt="\u05e9\u05dc\u05d1 @n@' in html  # "Step @n@ of @total@" in Hebrew
