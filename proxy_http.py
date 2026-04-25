import socket
from reliable_UDP import ReliableUDP

def run_proxy():
    # Setup addresses
    PROXY_TCP_HOST = '127.0.0.1'
    PROXY_TCP_PORT = 8081  # The browser will connect here
    UDP_SERVER_ADDR = ('127.0.0.1', 8080) # Your custom server is here

    # 1. Create a standard TCP socket for the Web Browser
    tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_socket.bind((PROXY_TCP_HOST, PROXY_TCP_PORT))
    tcp_socket.listen(1)

    print(f"[PROXY] Listening for web browsers on http://{PROXY_TCP_HOST}:{PROXY_TCP_PORT}")

    while True:
        # 2. Wait for Chrome/Firefox/Edge to connect via TCP
        browser_conn, browser_addr = tcp_socket.accept()
        print(f"\n[PROXY] Browser connected from {browser_addr}")

        # 3. Receive the HTTP request from the browser
        request_data = browser_conn.recv(4096)

        if not request_data:
            browser_conn.close()
            continue

        print("[PROXY] Request received from browser. Forwarding to UDP Server...")

        # 4. Act as the Reliable UDP Client to talk to your Server
        udp_client = ReliableUDP('127.0.0.1', 0)

        try:
            # 5. Handshake and send the request via UDP
            udp_client.connect(UDP_SERVER_ADDR)
            udp_client.send_reliable(request_data, UDP_SERVER_ADDR)

            # 6. Wait for the response from your UDP Server
            response_data, _ = udp_client.recv_reliable()
            print("[PROXY] Response received from UDP Server. Forwarding to browser...")

            # 7. Send the final response back to the browser via TCP
            browser_conn.sendall(response_data)

            # 8. Teardown the custom UDP connection
            udp_client.close(UDP_SERVER_ADDR)

        except Exception as e:
            print(f"[PROXY] Error communicating with UDP server: {e}")

        finally:
            # Close the TCP connection with the browser
            browser_conn.close()

if __name__ == "__main__":
    run_proxy()