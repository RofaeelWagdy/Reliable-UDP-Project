import time
import struct
import subprocess
from reliable_UDP import ReliableUDP


def test_checksum():
    print("\n--- Test 1: Checksum ---")
    client = ReliableUDP("127.0.0.1", 0)
    packet = client.create_packet(0, 0, 0, b"data")
    bad_packet = client.simulate_false_checksum(packet)

    seq, ack, flags, chksum, data = client.parse_packet(bad_packet)
    verify_header = struct.pack("!IIHH", seq, ack, flags, 0)

    if client._calculate_checksum(verify_header + data) != chksum:
        print("[PASS] Checksum detected corruption successfully.")
    else:
        print("[FAIL] Checksum did not detect corruption.")
    client.sock.close()


def test_connection_and_http():
    print("\n--- Test 2: Connection and HTTP Request ---")
    print("Starting http_server.py...")
    # Runs the actual HTTP server in a separate standard background process
    server_process = subprocess.Popen(["python", "http_server.py"])
    time.sleep(1)

    try:
        client = ReliableUDP("127.0.0.1", 0)
        client.connect(("127.0.0.1", 8080))

        request = "GET /index.html HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n"
        client.send_reliable(request.encode('utf-8'), ("127.0.0.1", 8080))

        response, _ = client.recv_reliable()
        resp_text = response.decode('utf-8', errors='replace')

        if "HTTP/1.0 200 OK" in resp_text:
            print("[PASS] Basic HTTP GET worked successfully!")
        else:
            print("[FAIL] Basic HTTP GET failed.")

        client.close(("127.0.0.1", 8080))
        time.sleep(0.5)

    finally:
        # Shuts down the server automatically
        server_process.terminate()


def test_loss_and_retransmission():
    print("\n--- Test 3: Retransmission with Packet Loss and Corruption ---")
    print("Starting http_server.py...")
    # Runs the actual HTTP server in a separate standard background process
    server_process = subprocess.Popen(["python", "http_server.py"])
    time.sleep(1)

    try:
        client = ReliableUDP("127.0.0.1", 0, timeout=1.0)
        print("Setting client loss rate to 30% and corruption rate to 30%...")

        # This will forcefully drop/corrupt packets, making it naturally time out and resend
        client.set_simulation_rates(loss_rate=0.3, corruption_rate=0.3)

        client.connect(("127.0.0.1", 8080))

        request = "GET /index.html HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n"
        print("Sending request over unreliable network (look for timeout logs)...")
        client.send_reliable(request.encode('utf-8'), ("127.0.0.1", 8080))

        response, _ = client.recv_reliable()
        resp_text = response.decode('utf-8', errors='replace')

        if "HTTP/1.0 200 OK" in resp_text:
            print("[PASS] Still received HTTP response despite packet loss and corruption!")
        else:
            print("[FAIL] Failed to receive response.")

        client.close(("127.0.0.1", 8080))
        time.sleep(0.5)

    finally:
        # Shuts down the server automatically
        server_process.terminate()


if __name__ == "__main__":
    print("==============================")
    print("   Running Simple Testcases   ")
    print("==============================")

    test_checksum()
    test_connection_and_http()
    test_loss_and_retransmission()

    print("\n==============================")
    print("   All tests finished!        ")
    print("==============================")
