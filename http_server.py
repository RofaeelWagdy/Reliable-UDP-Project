import os
from time import process_time_ns

from reliable_UDP import ReliableUDP

def run_server():
    # Start the Reliable Engine
    server = ReliableUDP('127.0.0.1', 8080, is_server=True)  # True to act as the server

    while True:

        # Wait for Handshake
        client_addr = server.accept_connection()

        # Receive the HTTP Request
        print("[SERVER] Waiting for the client's HTTP request...")
        request_bytes, _ = server.recv_reliable()
        request_str = request_bytes.decode('utf-8') # Convert bytes to string
        print(f"\n[SERVER]\n --- Received Request ---\n{request_str}")

        # Parse the Request
        lines = request_str.split('\r\n') # Splits the request into lines
        request_line = lines[0].split(' ')

        method = request_line[0] # GET, POST, etc.
        filepath = request_line[1] # The requested file path

        # Strip the leading '/' from the filepath
        if filepath.startswith('/'):
            filepath = filepath[1:]
        if filepath == '': # If the filepath is empty, serve the index.html file
            filepath = 'index.html'

        # Handle Methods
        if method == 'GET':
            if os.path.exists(filepath):
                # File exists -> 200 OK
                with open(filepath, 'rb') as f:
                    file_data = f.read()

                # Format the response headers
                headers = f"HTTP/1.0 200 OK\r\nContent-Length: {len(file_data)}\r\n\r\n"
                response = headers.encode('utf-8') + file_data
            else:
                # File missing -> 404 NOT FOUND
                error_body = "<h1>Error 404: File Not Found</h1>"
                headers = f"HTTP/1.0 404 NOT FOUND\r\nContent-Length: {len(error_body)}\r\n\r\n"
                response = headers.encode('utf-8') + error_body.encode('utf-8')

        elif method == 'POST':
            # Extract the body data (everything after the double \r\n\r\n)
            body = request_str.split('\r\n\r\n')[1]
            print(f"Received POST data: {body}")

            success_body = "<h1>POST Request Successful</h1>"
            headers = f"HTTP/1.0 200 OK\r\nContent-Length: {len(success_body)}\r\n\r\n"
            response = headers.encode('utf-8') + success_body.encode('utf-8')

        else:
            print("Unsupported method")
            continue

        # Send the Response back to the client
        print("[SERVER] SENDING RESPONSE...")
        server.send_reliable(response, client_addr)

        # 7. Close the connection as HTTP 1.0 closes the connection after one request
        server.close(client_addr)
        print("[SERVER] CONNECTION CLOSED.\n")
        print("#" * 50)
        print("[SERVER] Waiting for the next client...\n")

if __name__ == "__main__":
    run_server()