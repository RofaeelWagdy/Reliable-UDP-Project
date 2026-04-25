from reliable_UDP import ReliableUDP

def run_client():
    server_address = ('127.0.0.1', 8080)

    # Start the Reliable Engine
    client = ReliableUDP('127.0.0.1', 0)

    # Perform a three-way handshake
    client.connect(server_address)

    # Create the HTTP 1.0 GET Request
    http_request = (
        "GET /test.txt HTTP/1.0\r\n"
        "Host: 127.0.0.1\r\n"
        "User-Agent: MyCustomClient/1.0\r\n"
        "\r\n"
    )

    # Send the request
    print(f"[CLIENT] Sending Request:\n{http_request}")
    client.send_reliable(http_request.encode('utf-8'), server_address)

    # Wait for the server's response
    response_bytes, _ = client.recv_reliable()

    print("\n--- Received Response ---")
    print(response_bytes.decode('utf-8'))


    print("[CLIENT] Communication finished.")

if __name__ == "__main__":
    run_client()