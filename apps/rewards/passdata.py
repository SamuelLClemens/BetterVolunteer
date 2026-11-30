"""What a Wallet pass says, the same for every wallet (D6). One neutral record is built here and each wallet's module (googlewallet.py now; an Apple Wallet module later) turns it into its own format, so adding a wallet changes no rule here. The pass carries the holder's own name, the card number and the long-lived printed card link as its QR code: never a level, hours or an Active status, which would go stale on the phone."""

from dataclasses import dataclass

from apps.levels import printcard, services


@dataclass(frozen=True)
class PassData:
    brand: str
    program: str
    holder: str  # the member's own display name, shown on their own phone
    number: str  # the card number as printed, groups of four
    serial: str  # the number without spaces: stable, one pass per card
    barcode: str  # the printed card link (long-lived; a reissue ends it)
    colour: str  # hex background


def build(user, link_for, program, colour, brand="Better Volunteer"):
    """The pass of `user`'s card. `link_for(token)` gives the absolute address a scan opens."""
    card = services.card_for(user)
    return PassData(
        brand=brand,
        program=program,
        holder=user.display_name or "Member",
        number=services.display_number(card),
        serial=card.number,
        barcode=link_for(printcard.make_token(card)),
        colour=colour,
    )
