from plate_vision.serving.webhooks import (
    AlertEventType,
    InMemoryWebhookTransport,
    WebhookAlertDispatcher,
    WebhookAlertEvent,
)


def _make_event(event_id: str, plate_text: str = "34ABC123") -> WebhookAlertEvent:
    return WebhookAlertEvent(
        event_id=event_id,
        event_type=AlertEventType.WATCHLIST_HIT,
        timestamp_epoch_ms=1700000000000,
        country_code="TR",
        plate_text=plate_text,
        payload={"category": "stolen"},
    )


def test_webhook_dispatcher_list_deliveries_and_replay_success() -> None:
    transport = InMemoryWebhookTransport(status_codes=(503, 503, 503, 200))
    dispatcher = WebhookAlertDispatcher(
        "https://soc.example/webhook",
        "secret-key",
        transport=transport,
        max_retries=2,
    )

    first = dispatcher.dispatch(_make_event("evt-1"))
    assert first.delivered is False
    assert first.attempts == 3
    assert len(dispatcher.dead_letter_queue) == 1

    replayed = dispatcher.replay_dead_letters()
    assert len(replayed) == 1
    assert replayed[0].delivered is True
    assert len(dispatcher.dead_letter_queue) == 0

    assert dispatcher.list_deliveries(limit=0) == ()
    assert len(dispatcher.list_deliveries(limit=1)) == 1
    assert len(dispatcher.list_deliveries()) == 2


def test_webhook_dispatcher_replay_keeps_still_failing_events_in_dlq() -> None:
    transport = InMemoryWebhookTransport(status_codes=(500,))
    dispatcher = WebhookAlertDispatcher(
        "https://soc.example/webhook",
        "secret-key",
        transport=transport,
        max_retries=0,
    )
    dispatcher.dispatch(_make_event("evt-fail"))
    assert len(dispatcher.dead_letter_queue) == 1

    replayed = dispatcher.replay_dead_letters()
    assert len(replayed) == 1
    assert replayed[0].delivered is False
    assert len(dispatcher.dead_letter_queue) == 1
