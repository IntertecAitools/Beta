import tempfile, unittest
from pathlib import Path
import fitz
from extract_pdf import extract

class ExtractPdfTests(unittest.TestCase):
    def test_extracts_selectable_text_and_page_metadata_without_classifying(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'plan.pdf'
            doc=fitz.open(); page=doc.new_page(width=500,height=700); page.insert_text((50,60),'ROOM 101 - 500 L/s'); doc.save(path)
            result=extract(path)
            self.assertEqual(result['page_count'],1)
            self.assertIn('ROOM 101',result['pages'][0]['text'])
            self.assertEqual(result['classification_status'],'NOT_CLASSIFIED')

if __name__=='__main__': unittest.main()
