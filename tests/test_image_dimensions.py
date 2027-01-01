from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from memegen import Memegen

# PNG signature and IHDR through the width and height fields.
PNG_HEADER = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x02\x80\x00\x00\x01\xe0'


class ImageDimensionsTest(IsolatedAsyncioTestCase):
    async def send_meme(self, image, mime_type, text='hello'):
        response = SimpleNamespace(headers={'content-type': mime_type}, read=AsyncMock(return_value=image))
        bot = SimpleNamespace(
            templates={'test': {'lines': 1, 'styles': ['alt']}},
            meme_url='https://example.invalid',
            http=AsyncMock(),
            client=AsyncMock(),
        )
        bot.http.get.return_value = response
        bot.client.upload_media.return_value = 'mxc://example.invalid/meme'
        evt = AsyncMock()

        await Memegen.make_meme(bot, evt, 'test', text)

        evt.respond.assert_awaited_once()
        content = evt.respond.await_args.args[0].serialize()
        info = content['info']
        self.assertEqual(info['thumbnail_url'], content['url'])
        self.assertEqual(info['mimetype'], mime_type)
        self.assertEqual(info['size'], len(image))
        return info, info['thumbnail_info']

    async def test_png_dimensions(self):
        for info in await self.send_meme(PNG_HEADER, 'image/png'):
            self.assertEqual((info.get('w'), info.get('h')), (640, 480))

    async def test_gif_canvas_dimensions_with_alt_style(self):
        gif = b'GIF89a\x40\x01\xf0\x00'
        for info in await self.send_meme(gif, 'image/gif', 'hello;alt'):
            self.assertEqual((info.get('w'), info.get('h')), (320, 240))

    async def test_unavailable_dimensions_are_omitted(self):
        for image, mime_type in (
            (b'unknown', 'application/octet-stream'),
            (PNG_HEADER[:-1], 'image/png'),
            (b'GIF89a\x40', 'image/gif'),
            (b'GIF87a\x00\x00\xf0\x00', 'image/gif'),
        ):
            with self.subTest(image=image):
                for info in await self.send_meme(image, mime_type):
                    self.assertNotIn('w', info)
                    self.assertNotIn('h', info)
