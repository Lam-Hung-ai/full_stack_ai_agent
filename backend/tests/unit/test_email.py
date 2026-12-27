import logging
import smtplib

from app.infrastructure.email import Letter, deliver


class BrokenMailer:
    async def send(self, letter):
        raise smtplib.SMTPServerDisconnected("connection lost")


async def test_a_letter_that_cannot_be_sent_is_logged_not_raised(caplog):
    letter = Letter(to="an@example.com", subject="", body="secret link", purpose="test")
    with caplog.at_level(logging.WARNING):
        await deliver(BrokenMailer(), letter)
    assert "Could not send test letter" in caplog.text
    assert "secret link" not in caplog.text
