import ijson
from opensearchpy import OpenSearch, RequestsHttpConnection, helpers
from requests.auth import HTTPBasicAuth

# --- OpenSearch Connection Details ---
host = 'localhost'
port = 9200
auth = HTTPBasicAuth('admin', 'Inspire@0815')
index_name = 'customer_agent_conversations'

# --- JSON File Path ---
json_file_path = './data/ABCD/abcd_v1.1.json'

def create_opensearch_client():
    """
    Creates and returns an OpenSearch client.
    """
    client = OpenSearch(
        hosts=[{'host': host, 'port': port}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=False,
        ssl_assert_hostname=False,
        ssl_show_warn=False,
        connection_class=RequestsHttpConnection
    )
    return client

def create_index_if_not_exists(client, index_name):
    """
    Creates an OpenSearch index if it doesn't already exist.
    """
    if not client.indices.exists(index=index_name):
        client.indices.create(index=index_name)
        print(f"Created index: {index_name}")

def bulk_ingest_filtered_data(client, index_name, file_path, chunk_size=1000):
    """
    Reads a large JSON file in chunks, filters for customer/agent text,
    and ingests data into OpenSearch using the Bulk API.
    """
    with open(file_path, 'rb') as f:
        # ijson.items is a generator, so it's memory-efficient
        conversations = ijson.items(f, 'train.item')
        
        actions = []
        for i, conversation in enumerate(conversations):
            doc_id = conversation.get('convo_id')
            if not doc_id:
                continue

            # Filter for customer and agent text
            filtered_turns = []
            original_turns = conversation.get('original', [])
            for turn in original_turns:
                speaker = turn[0]
                text = turn[1]
                if speaker in ['customer', 'agent']:
                    filtered_turns.append(f"{speaker}: {text}")

            # Create a new, smaller document
            filtered_document = {
                "convo_id": doc_id,
                "text": " ".join(filtered_turns) # Joins all filtered texts into a single string
            }

            # Prepare the document for bulk ingestion
            action = {
                "_index": index_name,
                "_id": doc_id,
                "_source": filtered_document
            }
            actions.append(action)

            # Ingest documents in chunks
            if len(actions) >= chunk_size:
                helpers.bulk(client, actions)
                print(f"Ingested {i + 1} documents...")
                actions = []
        
        # Ingest any remaining documents
        if actions:
            helpers.bulk(client, actions)
            print(f"Ingested a total of {i + 1} documents.")

def main():
    client = create_opensearch_client()
    create_index_if_not_exists(client, index_name)
    
    print("Starting filtered bulk ingestion...")
    bulk_ingest_filtered_data(client, index_name, json_file_path)
    print("Filtered bulk ingestion complete.")

if __name__ == "__main__":
    main()