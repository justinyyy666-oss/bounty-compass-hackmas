import unittest
from bounty_compass import *
class Tests(unittest.TestCase):
    def test_positive(self):
        row={"title":"Test contest","url":"https://example.org/jam","content":"AI is allowed. Free entry. Cash prize $500. Deadline Jan 5."}
        self.assertEqual(triage(row)["score"],8)
        self.assertEqual(triage(row)["status"],"REVIEW REQUIRED")
    def test_no_invent(self):
        row={"title":"Unknown","url":"https://example.org/unknown","content":"Interesting event"}
        c=triage(row)
        self.assertEqual(c["score"],0)
        self.assertEqual(c["status"],"REVIEW REQUIRED")
        self.assertEqual(len(c["missing"]),5)
    def test_no_unsafe_url(self):
        self.assertEqual(shortlist([{"url":"file:///private","title":"bad","content":""}]),[])
        self.assertEqual(shortlist([{"url":"https://user:pass@example.org","title":"bad","content":""}]),[])
    def test_duplicate(self):
        a={"title":"Test","url":"https://example.org/jam?ref=x","content":"Cash prize"}
        b={"title":"Test","url":"https://example.org/jam?ref=y","content":"Free entry. AI allowed. Cash prize."}
        r=shortlist([a,b]); self.assertEqual(len(r),1); self.assertEqual(r[0]["score"],6)
    def test_unwrap_json(self):
        x={"content":[{"type":"text","text":json.dumps({"results":[{"url":"https://example.org","title":"x","content":"source"}]})}]}
        self.assertEqual(unwrap(x)[0]["title"],"x")
    def test_gateway_lock(self):
        for url in ["https://evil.com/v1/gateway/x","https://api.sprites.dev/else"]:
            with self.assertRaises(ValueError): MCP(url)
    def test_fixture_identified(self):
        self.assertIn("OFFLINE",markdown(report([],"OFFLINE TEST FIXTURE",0)))
if __name__=="__main__": unittest.main()
