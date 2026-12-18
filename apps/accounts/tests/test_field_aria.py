"""A field with errors is tied to them: the input (or a group's fieldset) points at the error list by aria-describedby and the input says aria-invalid."""

import re

JOIN = "/en/join/"


def test_every_input_with_errors_points_at_its_error_list(client):
    html = client.post(JOIN, {"email": "bad", "door": "member"}).content.decode()
    assert 'id="id_email_error"' in html and 'id="id_birth_date_error"' in html
    email = re.search(r"<input[^>]*type=\"email\"[^>]*>", html).group(0)
    assert 'aria-invalid="true"' in email and "id_email_error" in email
    group = re.search(r"<fieldset[^>]*>", html).group(0)
    assert "id_birth_date_error" in group
    boxes = re.findall(r"<input[^>]*name=\"birth_date_(?:day|month|year)\"[^>]*>", html)
    assert len(boxes) == 3
    assert all("id_birth_date_error" in box and 'aria-invalid="true"' in box for box in boxes)


def test_a_clean_form_has_no_error_pointers(client):
    html = client.get(JOIN).content.decode()
    assert "_error" not in html
