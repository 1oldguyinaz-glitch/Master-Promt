import sqlite3
import unittest
import sales_command as s

class SalesLedgerTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.row_factory=sqlite3.Row
        self.c.execute("PRAGMA foreign_keys=ON")
        s.init(self.c)
        self.id=s.lead(self.c,{"email":"owner@example.com","campaign":"Pilot"})["id"]
    def tearDown(self):
        self.c.close()
    def test_lead_dedup(self):
        a=s.lead(self.c,{"email":"OWNER@example.com","name":"Updated","campaign":"Later"})
        self.assertEqual(a["id"],self.id)
        self.assertEqual(s.data(self.c)["leads"][0]["campaign"],"Pilot")
    def test_event_dedup(self):
        d={"lead_id":self.id,"kind":"payment_received","source":"stripe","external_id":"evt_1","amount_cents":50000}
        self.assertFalse(s.event(self.c,d)["duplicate"])
        self.assertTrue(s.event(self.c,d)["duplicate"])
        self.assertEqual(len(s.data(self.c)["events"]),1)
        with self.assertRaises(ValueError): s.event(self.c,{**d,"amount_cents":100})
    def test_bad_event(self):
        with self.assertRaises(ValueError): s.event(self.c,{"lead_id":self.id,"kind":"payment_received","amount_cents":-10})
        with self.assertRaises(ValueError): s.event(self.c,{"lead_id":self.id,"kind":"email_sent","source":"gmail"})
        with self.assertRaises(ValueError): s.event(self.c,{"lead_id":self.id,"kind":"subscription_started","amount_cents":9900})
    def test_import(self):
        row={"email":"new@example.com","kind":"email_sent","source":"gmail","external_id":"msg_1"}
        self.assertEqual(s.import_events(self.c,{"events":[row,row]}),{"created":1,"duplicates":1})
        self.assertEqual(len(s.data(self.c)["leads"]),2)
    def test_no_simulation(self):
        self.assertEqual(s.data(self.c)["events"],[])
        self.assertEqual(s.data(self.c)["mode"],"owner-recorded")
if __name__=="__main__":
    unittest.main()
