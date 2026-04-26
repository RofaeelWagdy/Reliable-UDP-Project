import socket
import struct
import random

class ReliableUDP:
    def __init__(self, host, port, is_server=False, timeout=2.0, recv_bufsize=65535): # false for a client object
        # Use python UDP socket
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) # Creating the UDP socket with IPv4
        self.host = host
        self.port = port
        self.is_server = is_server
        self.recv_bufsize = int(recv_bufsize)
        self.timeout = float(timeout) # Wait before retransmitting
        self.sock.settimeout(self.timeout) # Throw a socket.timeout error

        # is_server is true, then it's a server object and need to be bind it
        if is_server:
            self.sock.bind((self.host, self.port))

            # If port was 0 (client), update to the actual assigned port
            # self.port = self.sock.getsockname()[1]

        self.seq_num = 0 # Sequence numbers option is just 0 or 1 for using Stop & Wait
        self.expected_seq_num = 0 # To check for duplicate packets

        # Flags for handshake and teardown
        self.FLAG_SYN = 1 #0001b
        self.FLAG_ACK = 2 #0010b
        self.FLAG_SYNACK = self.FLAG_SYN | self.FLAG_ACK #0011b
        self.FLAG_FIN = 4 #0100b

        # Simulation modifiers
        self.simulate_loss_rate = 0.0 # Network is perfect
        self.simulate_corruption_rate = 0.0 # Network is perfect

    # 1.PACKET CREATION & PARSING

    def create_packet(self, seq, ack, flags, data=b""):
        """Packs header and data into a single packet"""
        # Header format: Sequence Number (int), Ack Number (int), Flags (short), Checksum (short)
        # Using 0 as a placeholder for the checksum temporarily
        temp_header = struct.pack('!IIHH', seq, ack, flags, 0)
        packet_without_checksum = temp_header + data

        # Calculate the checksum of packets before sending them and include them in the packet
        chksum = self._calculate_checksum(packet_without_checksum)

        # Re-pack with the actual checksum
        header = struct.pack('!IIHH', seq, ack, flags, chksum)
        return header + data

    def parse_packet(self, packet):
        """Unpacks the packet back into header's variables and data"""
        header = packet[:12] # The first 12 bytes are !IIHH struct (4 + 4 + 2 + 2 = 12 bytes)
        data = packet[12:]
        seq, ack, flags, chksum = struct.unpack('!IIHH', header)
        return seq, ack, flags, chksum, data

    # 2.ERROR DETECTION & SIMULATION

    def _calculate_checksum(self, data):
        """Checksum Algo with 16-bit (2 bytes)"""
        if len(data) % 2 == 1:
            data += b'\0' # Add an empty bit to the odd number
        sum = 0
        for i in range(0, len(data), 2): # Loop through every 2 bytes
            w = (data[i] << 8) + (data[i+1])
            sum += w
        sum = (sum >> 16) + (sum & 0xffff)
        sum = ~sum & 0xffff # One's Complement
        return sum

    def set_simulation_rates(self, loss_rate, corruption_rate):
        """Set the simulation rate manually"""
        self.simulate_loss_rate = loss_rate
        self.simulate_corruption_rate = corruption_rate

    def simulate_false_checksum(self, packet):
        """A method to simulate a false checksum to see what happens."""
        # Flip a bit in the packet to ruin the checksum
        packet_list = bytearray(packet) # Convert to bytearray to modify in place as the bytes are immutable
        packet_list[-1] ^= 0xFF # Flip the last byte
        return bytes(packet_list) # Convert back to bytes

    # 3.FLOW CONTROL (STOP-AND-WAIT)

    def send_reliable(self, data, dest_addr):
        """Sends data using Stop-and-wait"""
        packet = self.create_packet(self.seq_num, 0, 0, data)

        while True:
            # Implement packet loss and packet corruption
            packet_to_send = packet # Backup copy for the packet

            if random.random() < self.simulate_corruption_rate: # Threshold
                packet_to_send = self.simulate_false_checksum(packet_to_send)
                print("[SIMULATION] Corrupting packet intentionally.")


            if random.random() < self.simulate_loss_rate: # Threshold
                print("[SIMULATION] Dropping packet intentionally.")
                # We simply don't send it to simulate network loss
            else: # The packet survived and will be sent
                self.sock.sendto(packet_to_send, dest_addr)

            try:
                # Stop and wait for the ACK
                # The neglected variable is the sender of the ack {receiver}, and we already know who are talking to
                ack_packet, _ = self.sock.recvfrom(self.recv_bufsize) # Receive the ACK
                # The neglected variable is the data of the ACK
                seq, ack, flags, chksum, _ = self.parse_packet(ack_packet)

                # Check the checksum when receiving
                # Re-calculate checksum with 0 in the checksum field
                verify_header = struct.pack('!IIHH', seq, ack, flags, 0)
                if self._calculate_checksum(verify_header) != chksum:
                    print("[ERROR] Bad Checksum on ACK. Dropping.")
                    continue # Wait for timeout

                # If ACK is valid and matches our sequence number, move on!
                if flags & self.FLAG_ACK and ack == self.seq_num:
                    self.seq_num = 1 - self.seq_num # Toggle seq number (0 or 1)
                    break

            except socket.timeout:
                # The sender realizes that there is no ack received and timeout and resends it again
                print(f"[TIMEOUT] No ACK received for Seq {self.seq_num}. Retransmitting...")
                continue

    def recv_reliable(self):
        """Receives data, checks for errors, and sends ACKs"""
        while True:
            try:
                packet, addr = self.sock.recvfrom(self.recv_bufsize) # Receive packet and store sender IP
                seq, ack, flags, chksum, data = self.parse_packet(packet)

                # Check the checksum when receiving and if it is not correct, the packet is dropped
                verify_header = struct.pack('!IIHH', seq, ack, flags, 0)
                if self._calculate_checksum(verify_header + data) != chksum:
                    print("[RECEIVER] Corrupted packet received. Dropping silently.")
                    continue

                # Handle connection teardown (FIN): acknowledge then return an empty payload.
                # (Returning b"" keeps backwards compatibility with the existing recv_reliable() signature.)
                if flags & self.FLAG_FIN:
                    ack_packet = self.create_packet(0, seq, self.FLAG_ACK)
                    self.sock.sendto(ack_packet, addr)

                    # Resetting the sequence number for the next connection
                    if self.is_server:
                        self.seq_num = 0
                        self.expected_seq_num = 0

                    return b"", addr

                # Send ACK back
                ack_packet = self.create_packet(0, seq, self.FLAG_ACK)
                self.sock.sendto(ack_packet, addr)

                # Handle duplicate packets (if seq != expected_seq_num, it's a duplicate, so we acknowledged it but drop the data)
                if seq == self.expected_seq_num:
                    self.expected_seq_num = 1 - self.expected_seq_num
                    return data, addr

            except socket.timeout:
                continue

    # HANDSHAKE METHODS
    def connect(self, dest_addr):
        print("[CLIENT] Starting the 3-way handshake...")
        # Send SYN
        syn_packet = self.create_packet(0, 0, self.FLAG_SYN) # Mark this packet as a connection request

        while True:
            self.sock.sendto(syn_packet, dest_addr)

            try:
                # Wait for SYNACK
                response, _ = self.sock.recvfrom(self.recv_bufsize)
                seq, ack, flags, chksum, _ = self.parse_packet(response)

                # Verify checksum and check if it has both SYN and ACK flags
                verify_header = struct.pack('!IIHH', seq, ack, flags, 0)
                if self._calculate_checksum(verify_header) == chksum and flags == self.FLAG_SYNACK:
                    print("[CLIENT] Received SYNACK. Sending final ACK...")

                    # Send ACK
                    ack_packet = self.create_packet(0, seq, self.FLAG_ACK) # 0 As a dummy placeholder
                    self.sock.sendto(ack_packet, dest_addr)
                    print("[CLIENT] Connection established.")
                    break # Escape the loop, handshake successful!

            except socket.timeout:
                print("[CLIENT] Handshake timeout. Retrying SYN...")
                continue
    def accept_connection(self):
        print("[SERVER] Waiting for connection...")
        while True:
            try:
                # Wait for SYN
                packet, client_addr = self.sock.recvfrom(self.recv_bufsize)
                seq, ack, flags, chksum, _ = self.parse_packet(packet)

                # If the packet is valid and has only the SYN flag
                verify_header = struct.pack('!IIHH', seq, ack, flags, 0)
                if self._calculate_checksum(verify_header) != chksum:
                    continue

                # If a FIN arrives while we're waiting for a new SYN (e.g., client is closing), ACK it.
                if flags & self.FLAG_FIN:
                    fin_ack = self.create_packet(0, seq, self.FLAG_ACK)
                    self.sock.sendto(fin_ack, client_addr)
                    # Reset state and keep waiting for a real connection attempt.
                    self.seq_num = 0
                    self.expected_seq_num = 0
                    continue

                if flags == self.FLAG_SYN:
                    print(f"[SERVER] Received SYN from {client_addr}. Sending SYNACK...")

                    # Send SYNACK
                    synack_packet = self.create_packet(0, seq, self.FLAG_SYNACK)
                    self.sock.sendto(synack_packet, client_addr)

                    # Wait for the Client's ACK
                    ack_packet, _ = self.sock.recvfrom(self.recv_bufsize)
                    a_seq, a_ack, ack_flags, a_chksum, _ = self.parse_packet(ack_packet)
                    verify_ack_header = struct.pack('!IIHH', a_seq, a_ack, ack_flags, 0)

                    if self._calculate_checksum(verify_ack_header) == a_chksum and ack_flags == self.FLAG_ACK:
                        print("[SERVER] Connection established.")
                        return client_addr

            except socket.timeout:
                continue

    def close(self, dest_addr, wait_for_ack=None):
        """Connection teardown using FIN.

        - Server default: fire-and-forget FIN (does not block), to avoid stalling the server loop.
        - Client default: reliable FIN (retransmit until ACK), then close the UDP socket.
        """
        if wait_for_ack is None:
            wait_for_ack = (not self.is_server)

        print("Closing connection...")

        fin_packet = self.create_packet(self.seq_num, 0, self.FLAG_FIN)

        if wait_for_ack:
            while True:
                # Optional simulations
                packet_to_send = fin_packet
                if random.random() < self.simulate_corruption_rate:
                    packet_to_send = self.simulate_false_checksum(packet_to_send)
                    print("[SIMULATION] Corrupting FIN intentionally.")

                if random.random() < self.simulate_loss_rate:
                    print("[SIMULATION] Dropping FIN intentionally.")
                else:
                    self.sock.sendto(packet_to_send, dest_addr)

                try:
                    ack_packet, _ = self.sock.recvfrom(self.recv_bufsize)
                    a_seq, a_ack, a_flags, a_chksum, a_data = self.parse_packet(ack_packet)

                    verify_header = struct.pack('!IIHH', a_seq, a_ack, a_flags, 0)
                    if self._calculate_checksum(verify_header + a_data) != a_chksum:
                        continue

                    if (a_flags & self.FLAG_ACK) and a_ack == self.seq_num:
                        self.seq_num = 1 - self.seq_num
                        break

                except socket.timeout:
                    # Retransmit until ACK
                    continue

        else:
            # Backwards-compatible behavior: just send FIN once.
            self.sock.sendto(fin_packet, dest_addr)

        # Only close the physical socket if this is a client
        if not self.is_server:
            self.sock.close()

        # Resetting the sequence number for the next connection
        if self.is_server:
            self.seq_num = 0
            self.expected_seq_num = 0