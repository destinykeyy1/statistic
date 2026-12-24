import ijson
import json
import sys

def clean_chat(input_path, output_path):
    with open(input_path, 'rb') as f_in, open(output_path, 'w', encoding='utf-8') as f_out:
        for obj in ijson.items(f_in, 'messages.item'):
            if not isinstance(obj, dict) or 'text' not in obj:
                continue
            
            raw_text = obj.get('text')
            if isinstance(raw_text, list):
                text = ''.join(
                    part if isinstance(part, str) else part.get('text', '') 
                    for part in raw_text
                )
            else:
                text = str(raw_text)
            
            sender = obj.get('from') or obj.get('from_id')
            date = obj.get('date')
            record = {'from': sender, 'date': date, 'text': text}
            f_out.write(json.dumps(record, ensure_ascii=False) + '\n')
            
if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python script.py input.json output.jsonl")
        sys.exit(1)
    clean_chat(sys.argv[1], sys.argv[2])
