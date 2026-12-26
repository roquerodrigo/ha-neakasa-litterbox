from datetime import timedelta

import httpx
import pytest
import respx
from homeassistant.components.image import async_get_image
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError

from ..cloud import DEVICE_NAME, cat

PHOTO = "image.neakasa_m1_whiskers_photo"
PHOTO_URL = cat()["avatar"]
RESIGNED_URL = "https://photos.example.com/cat.png?signature=second"
REPLACED_URL = "https://photos.example.com/new.png?signature=third"


def _png(content: bytes) -> httpx.Response:
    return httpx.Response(200, content=content, headers={"content-type": "image/png"})


@pytest.fixture
def poll_with(cloud, poll, freezer):
    async def _poll(**changes) -> None:
        cloud.cats[DEVICE_NAME] = [cat(**changes)]
        freezer.tick(timedelta(minutes=10))
        await poll()

    return _poll


async def test_serves_the_photo_with_its_content_type(hass, loaded_entry):
    with respx.mock:
        respx.get(PHOTO_URL).mock(return_value=_png(b"first"))
        image = await async_get_image(hass, PHOTO)
    assert (image.content, image.content_type) == (b"first", "image/png")


async def test_the_signed_url_is_not_exposed(hass, loaded_entry):
    state = hass.states.get(PHOTO)
    assert "signature" not in f"{state.state} {state.attributes}"


async def test_a_new_signature_of_the_same_photo_changes_nothing(hass, poll_with):
    before = hass.states.get(PHOTO).state
    with respx.mock:
        route = respx.get(PHOTO_URL).mock(return_value=_png(b"first"))
        await async_get_image(hass, PHOTO)
        await poll_with(avatar=RESIGNED_URL)
        image = await async_get_image(hass, PHOTO)
    assert hass.states.get(PHOTO).state == before
    assert image.content == b"first"
    assert route.call_count == 1


async def test_a_replaced_photo_is_downloaded_again(hass, poll_with):
    before = hass.states.get(PHOTO).state
    with respx.mock:
        respx.get(PHOTO_URL).mock(return_value=_png(b"first"))
        respx.get(REPLACED_URL).mock(return_value=_png(b"second"))
        await async_get_image(hass, PHOTO)
        await poll_with(avatar=REPLACED_URL, path="user/1/catbox/box/2.png")
        image = await async_get_image(hass, PHOTO)
    assert hass.states.get(PHOTO).state != before
    assert image.content == b"second"


async def test_a_cat_without_a_photo_is_unknown(hass, poll_with):
    await poll_with(avatar="", path="")
    assert hass.states.get(PHOTO).state == STATE_UNKNOWN
    with pytest.raises(HomeAssistantError):
        await async_get_image(hass, PHOTO)


async def test_a_failed_download_is_retried_on_the_next_request(hass, loaded_entry):
    with respx.mock:
        route = respx.get(PHOTO_URL).mock(
            side_effect=[httpx.Response(403), _png(b"first")]
        )
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, PHOTO)
        image = await async_get_image(hass, PHOTO)
    assert image.content == b"first"
    assert route.call_count == 2


async def test_the_photo_goes_with_a_litter_box_that_is_left_out(hass, cloud, poll):
    cloud.devices = []
    await poll()
    assert hass.states.get(PHOTO).state == STATE_UNAVAILABLE
