"""Every page opens with a kitchen that older versions filled. A new setting must not take a name that an old version used for something else:
0.8.0 did that with 'look' and the kitchen page failed (incident of 27 December 2026)."""
import datetime, unittest

from starlette.testclient import TestClient

from app.logic.kitchen import Kitchen
from app.web import create

OLD = {'look': 'dutch'}                                          # setting -> what an old version kept in it and no version uses now. Add, never remove


class OldSettings(unittest.TestCase):
    def test_every_page_opens(self):
        kitchen = Kitchen(':memory:')
        for name, value in OLD.items():
            kitchen.set(name, value)
        client = TestClient(create(kitchen), base_url='http://localhost')
        kitchen.put('salmon', place='fridge', date=(kitchen.today() + datetime.timedelta(1)).isoformat())
        for page in ('/', '/cook', '/cook?protein=least-30', '/shopping', '/learn', '/week', '/me', '/elements'):
            self.assertEqual(client.get(page).status_code, 200, page)

    def test_the_view_is_kept(self):
        kitchen = Kitchen(':memory:')
        kitchen.set('look', 'dutch')
        client = TestClient(create(kitchen), base_url='http://localhost')
        self.assertEqual(client.post('/look', data={'show': ['days'], 'sort': 'name'}, headers={'Origin': 'http://localhost'}, follow_redirects=False).status_code, 303)
        self.assertEqual(kitchen.get('kitchen_view')['sort'], 'name')
        self.assertEqual(kitchen.get('look'), 'dutch')


if __name__ == '__main__':
    unittest.main()
