Computer Networks - Course Reader, Chapters 1 to 5

Chapter 1. What a Network Is

A computer network is a set of devices connected so that they can exchange data. The devices at the edge of the network, such as laptops, phones and servers, are called hosts or end systems. The devices inside the network that move data along, such as switches and routers, are called packet switches.

Networks are often grouped by size. A local area network, or LAN, covers a small area such as a home, a school building or an office floor. A wide area network, or WAN, connects networks across cities or countries. The Internet is a network of networks: millions of separately managed networks that agree to exchange traffic using common rules.

Those common rules are called protocols. A protocol defines the format and order of messages exchanged between two or more communicating parties, and the actions taken when a message is sent or received. Without shared protocols, a laptop made by one company could not talk to a server built by another.

Data on the Internet is sent using packet switching. A long message is broken into smaller pieces called packets. Each packet travels through the network independently and may take a different path. Packet switching makes efficient use of links because many users can share the same link, but packets may have to wait in queues when a link is busy.

The older alternative is circuit switching, used by the traditional telephone network. In circuit switching, a dedicated path with fixed capacity is reserved for the whole conversation before any data is sent. This guarantees a constant rate, but the reserved capacity is wasted during silent periods.

Chapter 2. Layers and the Protocol Stack

To manage complexity, network designers organise protocols into layers. Each layer provides a service to the layer above it and relies on the services of the layer below it. A change inside one layer, such as a new kind of cable, does not require changes in the other layers.

The Internet protocol stack has five layers. From top to bottom they are the application layer, the transport layer, the network layer, the link layer and the physical layer. The seven-layer OSI model adds a presentation layer and a session layer, but these two functions are usually handled inside applications on the Internet.

The application layer is where network applications and their protocols live. Examples include HTTP for the web, SMTP for sending email and DNS for translating names into addresses. A piece of data at this layer is called a message.

The transport layer carries application messages between the two end points of a communication. The two main transport protocols on the Internet are TCP and UDP. A piece of data at the transport layer is called a segment.

The network layer moves packets, called datagrams, from the source host to the destination host across many routers. Its key protocol is the Internet Protocol, IP. The link layer moves frames between neighbouring devices, for example across one Wi-Fi hop or one Ethernet cable. The physical layer moves the individual bits over the medium, such as copper wire, optical fibre or radio waves.

When data is sent, each layer adds its own header in front of the data it receives from the layer above. This process is called encapsulation. At the receiver, each layer removes its header and passes the remaining data up, which is called decapsulation.

Chapter 3. Addressing and Naming

Every device on the Internet that sends or receives IP traffic needs an IP address. An IPv4 address is 32 bits long and is usually written as four decimal numbers separated by dots, such as 192.168.1.10. Because 32 bits allow only about 4.3 billion addresses, the world has largely run out of new IPv4 addresses.

IPv6 was designed to solve this shortage. An IPv6 address is 128 bits long and is written as eight groups of hexadecimal digits separated by colons. IPv6 provides so many addresses that every device can have its own globally unique address.

Many home networks use network address translation, or NAT, to share a single public IPv4 address among many devices. The home router gives each device a private address, such as one beginning with 192.168, and rewrites outgoing packets so that they appear to come from the router's public address.

Devices usually receive their IP address automatically through DHCP, the Dynamic Host Configuration Protocol. When a laptop joins a network, it broadcasts a request, and a DHCP server replies with an address, the address of the local router, called the default gateway, and the address of a DNS server.

People prefer names such as example.com to numeric addresses. The Domain Name System, DNS, is a distributed database that translates host names into IP addresses. No single server holds every name. Instead, root servers point to top-level domain servers, such as those for .com or .vn, which in turn point to the authoritative servers for each domain. To reduce delay and load, DNS answers are cached for a period of time called the time to live, or TTL.

A port number identifies a specific application process on a host. For example, web servers normally listen on port 80 for HTTP and port 443 for HTTPS. The combination of an IP address and a port number is called a socket address.

Chapter 4. The Transport Layer: TCP and UDP

UDP, the User Datagram Protocol, is a simple, connectionless protocol. It sends each segment without first setting up a connection and does not guarantee delivery or order. Because it adds very little overhead and delay, UDP is used by applications that value speed over perfect reliability, such as online games, live video calls and DNS queries.

TCP, the Transmission Control Protocol, is connection-oriented and reliable. Before sending data, the client and server perform a three-way handshake: the client sends a SYN segment, the server answers with a SYN-ACK segment, and the client replies with an ACK segment. After the handshake, the connection is established.

TCP guarantees that data arrives complete and in order. It numbers every byte with a sequence number, and the receiver sends acknowledgements for the data it has received. If an acknowledgement does not arrive before a timer expires, the sender retransmits the missing data.

TCP also performs flow control, which prevents a fast sender from overwhelming a slow receiver. The receiver advertises a receive window that tells the sender how much more data it can accept.

Congestion control is different from flow control. Congestion control protects the network itself from being overloaded. TCP starts with a small congestion window and increases it quickly during a phase called slow start. When it detects packet loss, which it treats as a sign of congestion, it reduces its sending rate. This behaviour is known as additive increase, multiplicative decrease.

Chapter 5. Security Basics

Data travelling over a network can be read or changed by anyone who controls a link or router along the path. Network security aims to provide confidentiality, integrity and authentication. Confidentiality means only the intended receiver can understand the message. Integrity means the message has not been altered. Authentication means each side can confirm the identity of the other.

Encryption provides confidentiality. In symmetric key encryption, the sender and receiver share the same secret key, which is fast but raises the problem of how to share the key safely. In public key encryption, each party has a public key that anyone may know and a private key that is kept secret. A message encrypted with someone's public key can only be decrypted with their private key.

In practice, protocols combine both methods. TLS, the protocol that secures HTTPS, uses public key cryptography during its handshake to agree on a shared session key, and then uses fast symmetric encryption for the rest of the connection.

A digital certificate links a public key to an identity, such as a website's domain name. Certificates are signed by trusted organisations called certificate authorities. When a browser connects to a site over HTTPS, it checks that the certificate is valid and was signed by an authority it trusts; if not, it shows a warning.

A firewall is a system that filters traffic between a trusted network and an untrusted one, based on rules such as allowed addresses, ports and protocols. A firewall can block unwanted incoming connections, but it cannot protect users who willingly download malicious software, so security also depends on user behaviour.
