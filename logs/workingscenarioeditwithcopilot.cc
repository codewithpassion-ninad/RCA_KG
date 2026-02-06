/*
 * 5G NR UPF Failure Simulation with RCA-Grade Logging
 * Integrates: 5G-LENA (nr-module) + Structured CSV Logging + Packet Inspection
 */

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/applications-module.h"
#include "ns3/point-to-point-epc-helper.h"
#include "ns3/nr-module.h"
#include "ns3/config-store-module.h"
#include "ns3/internet-apps-module.h"
#include "ns3/flow-monitor-module.h"
#include "ns3/buildings-module.h"
#include "ns3/antenna-module.h"
#include "ns3/ipv4-header.h"

#include <fstream>
#include <iomanip>
#include <map>
#include <string>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE ("NrUpfRcaSimulation");

// ===========================================================================
//  RCA LOGGING INFRASTRUCTURE
// ===========================================================================

std::ofstream rcaLogFile;

// Context to map IP addresses back to User IDs for logs
struct UeContext {
    uint64_t imsi;
    uint32_t teid; // Simulated TEID
    Ipv4Address ip;
    uint32_t upfId; // Which UPF this UE is associated with
};

// Global Lookup Table: IP (uint32) -> Context
std::map<uint32_t, UeContext> g_ueMap;

// Global map to track UE to UPF associations
std::map<uint32_t, uint32_t> g_ueToUpfMap; // UE index -> UPF ID

// Global state tracking
bool g_upfFailureActive = false;
uint64_t g_totalPacketsDropped = 0;
std::map<uint32_t, uint64_t> g_uePacketDropCount; // UE IP -> drop count

void 
RcaLog (std::string component, std::string severity, std::string event, std::string details)
{
    if (rcaLogFile.is_open()) 
    {
        rcaLogFile << std::fixed << std::setprecision(6) << Simulator::Now ().GetSeconds () << ","
                   << component << "," << severity << "," << event << "," << details << std::endl;
    }
    // Also print critical events to console
    if (severity == "CRITICAL" || severity == "WARNING") 
    {
        NS_LOG_UNCOND ("[" << severity << "] " << component << ": " << event << " - " << details);
    }
}

// ===========================================================================
//  FAILURE SIMULATION & TRACING
// ===========================================================================

// Callback: Triggered whenever the UPF (N6 Interface) drops a packet
// This allows us to inspect WHO was dropped and WHY.
static void UpfDropTracer (Ptr<const Packet> p) 
{
    // We expect IPv4 packets on this link. 
    // Note: On N6 (PointToPoint), there might be a PPP header, but typically 
    // ns-3 strips it before this trace or we look at the IP layer trace.
    // Let's assume the packet passed here is the IP packet.
    
    Ptr<Packet> copy = p->Copy();
    Ipv4Header ipHeader;
    
    // Attempt to remove PPP header if present (2 bytes) to find IP
    // In many ns-3 P2P traces, the trace includes the PPP header.
    // PPP Header is usually 2 bytes (0xff 0x03) + Protocol (2 bytes). 
    // However, PhyRxDrop on P2P might be raw.
    // A safer bet in ns-3 simulation logic without complex parsing 
    // is to assume the packet is mostly IP or check size.
    
    if (copy->GetSize() < 20) return; // Too small for IPv4

    // Try detecting IP header. 
    // In a rigorous C++ env, we'd check the protocol field. 
    // Here we will peek.
    copy->PeekHeader(ipHeader);

    Ipv4Address dstIp = ipHeader.GetDestination();
    
    // RCA Logic: Match Drop -> User
    std::string impactedUser = "Unknown_External";
    uint32_t upfId = 0;
    
    // Check if Destination is one of our UEs (Downlink Drop)
    if (g_ueMap.count(dstIp.Get())) 
    {
        UeContext ctx = g_ueMap[dstIp.Get()];
        std::stringstream ss;
        ss << "IMSI=" << ctx.imsi << ";TEID=" << ctx.teid;
        impactedUser = ss.str();
        upfId = ctx.upfId;
        g_uePacketDropCount[dstIp.Get()]++;
    }
    
    // Log every packet drop for RCA visibility
    g_totalPacketsDropped++;
    std::stringstream details;
    details << "Packet_Dropped; Impacted_Subscriber=[" << impactedUser 
            << "]; UPF_ID=" << upfId
            << "; Dst_IP=" << dstIp 
            << "; Reason=UPF_HARDWARE_FAILURE"
            << "; Total_Drops_This_Session=" << g_totalPacketsDropped;
    
    RcaLog("UPF_DP", "ERROR", "GTP_U_DROP", details.str());
}

void StartUpfFailure (Ptr<NetDevice> dev)
{
    Ptr<PointToPointNetDevice> p2pDev = DynamicCast<PointToPointNetDevice> (dev);
    if (!p2pDev) return;

    g_upfFailureActive = true;
    g_totalPacketsDropped = 0;
    g_uePacketDropCount.clear();

    // 1. Apply the Error Model (The Mechanism)
    Ptr<RateErrorModel> em = CreateObject<RateErrorModel> ();
    em->SetAttribute ("ErrorUnit", EnumValue (RateErrorModel::ERROR_UNIT_PACKET));
    em->SetAttribute ("ErrorRate", DoubleValue (1.0)); // 100% loss
    p2pDev->SetReceiveErrorModel (em);

    // 2. Hook the Trace (The Observer)
    // When the ErrorModel discards a packet, PhyRxDrop is fired on P2P devices
    p2pDev->TraceConnectWithoutContext ("PhyRxDrop", MakeCallback (&UpfDropTracer));

    // 3. Log the Root Cause (The Event)
    RcaLog("UPF_CP", "CRITICAL", "PROCESS_CRASH", "UPF_Packet_Processing_Function_Terminated_Unexpectedly");
    RcaLog("OAM", "ALERT", "ALARM_RAISED", "N6_Interface_Link_Down_Detected");
    RcaLog("UPF", "CRITICAL", "SERVICE_UNAVAILABLE", "UPF_3_UNAVAILABLE - All_UEs_0_to_4_affected");
}

void StopUpfFailure (Ptr<NetDevice> dev)
{
    Ptr<PointToPointNetDevice> p2pDev = DynamicCast<PointToPointNetDevice> (dev);
    if (!p2pDev) return;

    g_upfFailureActive = false;

    // 1. Remove Error Model
    p2pDev->SetReceiveErrorModel (nullptr);
    
    // 2. Unhook Trace (Optional, but cleaner)
    p2pDev->TraceDisconnectWithoutContext ("PhyRxDrop", MakeCallback (&UpfDropTracer));

    // 3. Log Recovery with statistics
    std::stringstream recoveryDetails;
    recoveryDetails << "Total_Packets_Dropped=" << g_totalPacketsDropped;
    
    RcaLog("UPF_CP", "INFO", "PROCESS_RESTART", "UPF_Service_Restored");
    RcaLog("OAM", "INFO", "ALARM_CLEARED", "N6_Interface_Traffic_Normal");
    RcaLog("UPF", "INFO", "SERVICE_RESTORED", recoveryDetails.str());
    
    // Log affected UEs
    for (auto& entry : g_uePacketDropCount) {
        uint32_t ueIp = entry.first;
        uint64_t dropCount = entry.second;
        if (g_ueMap.count(ueIp)) {
            UeContext ctx = g_ueMap[ueIp];
            std::stringstream ueDetails;
            ueDetails << "UE_IMSI=" << ctx.imsi << "; UPF_ID=" << ctx.upfId 
                      << "; Packets_Dropped=" << dropCount;
            RcaLog("RCA", "INFO", "AFFECTED_UE_ANALYSIS", ueDetails.str());
        }
    }
}

// ===========================================================================
//  SYNTHETIC CONTROL PLANE GENERATOR
// ===========================================================================
// Generates "boot-up" logs based on the actual UEs created in the sim
void SimulateControlPlaneSetup(NodeContainer ues, Ipv4InterfaceContainer ueIps) 
{
    RcaLog("AMF", "INFO", "SYSTEM_STARTUP", "AMF_Service_Initialized");
    RcaLog("SMF", "INFO", "SYSTEM_STARTUP", "SMF_Service_Initialized; Connected_to_3_UPFs");
    RcaLog("UPF", "INFO", "SYSTEM_STARTUP", "UPF_1_Initialized (Normal Load)");
    RcaLog("UPF", "INFO", "SYSTEM_STARTUP", "UPF_2_Initialized (Normal Load)");
    RcaLog("UPF", "INFO", "SYSTEM_STARTUP", "UPF_3_Initialized (HIGH CONGESTION MODE - LIMITED CAPACITY)");

    for (uint32_t i = 0; i < ues.GetN(); ++i) 
    {
        uint64_t imsi = 208930000000001 + i;
        uint32_t teid = 1000 + i;
        Ipv4Address ip = ueIps.GetAddress(i);

        // Assign UPF based on UE index
        // UEs 0-4 go to UPF 3 (high congestion)
        // UEs 5-11 go to UPF 1
        // UEs 12-19 go to UPF 2
        uint32_t upfId = 1; // Default
        if (i < 5) {
            upfId = 3; // High congestion UPF
        } else if (i < 12) {
            upfId = 1;
        } else {
            upfId = 2;
        }

        // Store in Global Map for RCA later
        UeContext ctx = {imsi, teid, ip, upfId};
        g_ueMap[ip.Get()] = ctx;
        g_ueToUpfMap[i] = upfId;

        // Schedule "Logs" to appear slightly staggered at start
        Simulator::Schedule(Seconds(0.01 + (i*0.005)), 
            &RcaLog, "AMF", "INFO", "N1_ATTACH_REQ", "SUPI=" + std::to_string(imsi) + "; UE_Index=" + std::to_string(i) + "; Reason=PowerOn");
        
        std::stringstream upfDetails;
        upfDetails << "SUPI=" << imsi << "; UE_IP=" << ip << "; TEID=" << teid << "; UPF_ID=" << upfId;
        
        Simulator::Schedule(Seconds(0.02 + (i*0.005)), 
            &RcaLog, "SMF", "INFO", "N4_SESSION_EST", upfDetails.str());
        
        std::stringstream routingLog;
        if (upfId == 3) {
            routingLog << "ROUTING_DECISION: UE_" << i << " (IMSI=" << imsi << ") -> UPF_" << upfId << " (HIGH_CONGESTION)";
        } else {
            routingLog << "ROUTING_DECISION: UE_" << i << " (IMSI=" << imsi << ") -> UPF_" << upfId << " (NORMAL_LOAD)";
        }
        
        Simulator::Schedule(Seconds(0.03 + (i*0.005)), 
            &RcaLog, "UPF", "INFO", "UE_ROUTING_ASSIGNED", routingLog.str());
    }
}

// Generate periodic health check logs during normal operation
void PeriodicHealthCheck() 
{
    std::stringstream details;
    if (g_upfFailureActive) {
        details << "UPF_3_Status=FAILED; UE_0-4_Affected=YES; Drop_Count=" << g_totalPacketsDropped;
        RcaLog("OAM", "CRITICAL", "HEALTH_CHECK", details.str());
    } else {
        details << "UPF_1_Status=HEALTHY; UPF_2_Status=HEALTHY; UPF_3_Status=HEALTHY; All_UEs_Connected=YES";
        RcaLog("OAM", "INFO", "HEALTH_CHECK", details.str());
    }
    
    // Schedule next health check
    if (Simulator::Now().GetSeconds() < 14.0) {
        Simulator::Schedule(Seconds(0.5), &PeriodicHealthCheck);
    }
}

// ===========================================================================
//  MAIN
// ===========================================================================

int main (int argc, char *argv[])
{
    // Open Log File
    rcaLogFile.open ("5g_complex_rca_events.csv");
    rcaLogFile << "Timestamp,Component,Severity,Event,Details" << std::endl;

    Time::SetResolution (Time::NS);

    // ================= EPC + NR HELPERS =================
    Ptr<NrPointToPointEpcHelper> epcHelper = CreateObject<NrPointToPointEpcHelper> ();
    Ptr<IdealBeamformingHelper> idealBeamformingHelper = CreateObject<IdealBeamformingHelper> ();
    Ptr<NrHelper> nrHelper = CreateObject<NrHelper> ();

    nrHelper->SetBeamformingHelper (idealBeamformingHelper);
    nrHelper->SetEpcHelper (epcHelper);

    // ================= OPERATION BAND =================
    CcBwpCreator ccBwpCreator;
    CcBwpCreator::SimpleOperationBandConf bandConf (28e9, 100e6, 1, BandwidthPartInfo::UMi_StreetCanyon);
    OperationBandInfo band = ccBwpCreator.CreateOperationBandContiguousCc (bandConf);
    nrHelper->InitializeOperationBand (&band);
    BandwidthPartInfoPtrVector allBwps = CcBwpCreator::GetAllBwps ({band});

    // ================= SCENARIO =================
    GridScenarioHelper gridScenario;
    
    // 1. Set the Geometry (Rows/Cols) FIRST
    gridScenario.SetRows (1);
    gridScenario.SetColumns (1);
    
    // 2. Set distances and heights (Optional but good practice)
    gridScenario.SetHorizontalBsDistance (50.0);
    gridScenario.SetVerticalBsDistance (50.0);
    gridScenario.SetBsHeight (30.0);
    gridScenario.SetUtHeight (1.5);
    
    // 3. Set Sectorization
    gridScenario.SetSectorization (GridScenarioHelper::SINGLE);

    // 4. CRITICAL: Do NOT call SetBsNumber manually if you set Rows/Cols.
    // The helper calculates BsNumber = Rows * Cols. 
    gridScenario.SetBsNumber (1);

    gridScenario.SetUtNumber (20); // 20 UEs total
    gridScenario.SetScenarioLength (100); // 2 * 50
    gridScenario.SetScenarioHeight (100); // 2 * 50
    
    gridScenario.CreateScenario ();

    NodeContainer ueLowLatContainer;
    for (uint32_t j = 0; j < gridScenario.GetUserTerminals ().GetN (); ++j) {
        ueLowLatContainer.Add(gridScenario.GetUserTerminals ().Get (j));
    }

    // ================= NR DEVICES =================
    NetDeviceContainer gnbDevs = nrHelper->InstallGnbDevice (gridScenario.GetBaseStations (), allBwps);
    NetDeviceContainer ueDevs = nrHelper->InstallUeDevice (ueLowLatContainer, allBwps);

    nrHelper->AssignStreams (gnbDevs, 10);
    nrHelper->AssignStreams (ueDevs, 20);

    for (auto it = gnbDevs.Begin (); it != gnbDevs.End (); ++it) DynamicCast<NrGnbNetDevice> (*it)->UpdateConfig ();
    for (auto it = ueDevs.Begin (); it != ueDevs.End (); ++it) DynamicCast<NrUeNetDevice> (*it)->UpdateConfig ();

    // ================= INTERNET + REMOTE HOST =================
    Ptr<Node> pgw = epcHelper->GetPgwNode ();
    
    // Create 3 UPF nodes
    NodeContainer upfNodes;
    upfNodes.Create (3);
    Ptr<Node> upf1 = upfNodes.Get (0); // Normal load
    Ptr<Node> upf2 = upfNodes.Get (1); // Normal load
    Ptr<Node> upf3 = upfNodes.Get (2); // High congestion
    
    NodeContainer remoteHostContainer;
    remoteHostContainer.Create (1);
    Ptr<Node> remoteHost = remoteHostContainer.Get (0);

    InternetStackHelper internet;
    internet.Install (remoteHostContainer);
    internet.Install (upfNodes); // Install stack on UPFs
    internet.Install (gridScenario.GetUserTerminals ()); // Install stack on UEs

    PointToPointHelper p2pN6;
    p2pN6.SetDeviceAttribute ("DataRate", DataRateValue (DataRate ("100Gb/s")));
    p2pN6.SetChannelAttribute ("Delay", TimeValue (Seconds (0.005)));

    // Create N6 links: PGW to each UPF
    NetDeviceContainer pgwToUpf1 = p2pN6.Install (pgw, upf1);
    NetDeviceContainer pgwToUpf2 = p2pN6.Install (pgw, upf2);
    NetDeviceContainer pgwToUpf3 = p2pN6.Install (pgw, upf3);
    
    // Create N6 links: Each UPF to Remote Host
    NetDeviceContainer upf1ToRemote = p2pN6.Install (upf1, remoteHost);
    NetDeviceContainer upf2ToRemote = p2pN6.Install (upf2, remoteHost);
    NetDeviceContainer upf3ToRemote = p2pN6.Install (upf3, remoteHost);

    Ipv4AddressHelper ipv4h;
    
    // Assign IPs for PGW-to-UPF links
    ipv4h.SetBase ("1.1.0.0", "255.255.0.0");
    Ipv4InterfaceContainer pgwUpf1Ips = ipv4h.Assign (pgwToUpf1);
    
    ipv4h.SetBase ("1.2.0.0", "255.255.0.0");
    Ipv4InterfaceContainer pgwUpf2Ips = ipv4h.Assign (pgwToUpf2);
    
    ipv4h.SetBase ("1.3.0.0", "255.255.0.0");
    Ipv4InterfaceContainer pgwUpf3Ips = ipv4h.Assign (pgwToUpf3);
    
    // Assign IPs for UPF-to-RemoteHost links
    ipv4h.SetBase ("2.1.0.0", "255.255.0.0");
    Ipv4InterfaceContainer upf1RemoteIps = ipv4h.Assign (upf1ToRemote);
    
    ipv4h.SetBase ("2.2.0.0", "255.255.0.0");
    Ipv4InterfaceContainer upf2RemoteIps = ipv4h.Assign (upf2ToRemote);
    
    ipv4h.SetBase ("2.3.0.0", "255.255.0.0");
    Ipv4InterfaceContainer upf3RemoteIps = ipv4h.Assign (upf3ToRemote);

    Ipv4StaticRoutingHelper ipv4RoutingHelper;
    
    // Remote host routes
    Ptr<Ipv4StaticRouting> remoteHostStaticRouting = ipv4RoutingHelper.GetStaticRouting (remoteHost->GetObject<Ipv4> ());
    remoteHostStaticRouting->AddNetworkRouteTo (Ipv4Address ("7.0.0.0"), Ipv4Mask ("255.0.0.0"), 1); // Route to UEs via UPF1
    remoteHostStaticRouting->AddNetworkRouteTo (Ipv4Address ("7.0.0.0"), Ipv4Mask ("255.0.0.0"), 2); // Route to UEs via UPF2
    remoteHostStaticRouting->AddNetworkRouteTo (Ipv4Address ("7.0.0.0"), Ipv4Mask ("255.0.0.0"), 3); // Route to UEs via UPF3

    // Assign IP to UEs
    Ipv4InterfaceContainer ueIps = epcHelper->AssignUeIpv4Address (NetDeviceContainer (ueDevs));

    // Setup Default Routes for UEs based on their assigned UPF
    for (uint32_t i = 0; i < gridScenario.GetUserTerminals ().GetN (); ++i) {
        Ptr<Ipv4StaticRouting> ueRouting = ipv4RoutingHelper.GetStaticRouting (
            gridScenario.GetUserTerminals ().Get (i)->GetObject<Ipv4> ());
        ueRouting->SetDefaultRoute (epcHelper->GetUeDefaultGatewayAddress (), 1);
    }

    nrHelper->AttachToClosestEnb (ueDevs, gnbDevs);

    // ================= RCA SETUP =================
    // Generate the "Control Plane" logs based on the actual UEs configured above
    SimulateControlPlaneSetup(ueLowLatContainer, ueIps);
    
    // Schedule periodic health checks
    Simulator::Schedule(Seconds(1.0), &PeriodicHealthCheck);

    // ================= APPLICATIONS =================
    uint16_t port = 1234;
    ApplicationContainer serverApps;
    
    // Server on UEs (Downlink Sink)
    UdpServerHelper dlPacketSinkLowLat (port);
    serverApps.Add (dlPacketSinkLowLat.Install (ueLowLatContainer));

    // Create clients on Remote Host for each UE, routed through their respective UPFs
    ApplicationContainer clientApps;
    for (uint32_t i = 0; i < ueLowLatContainer.GetN(); ++i) {
        OnOffHelper client ("ns3::UdpSocketFactory", InetSocketAddress (ueIps.GetAddress (i), port));
        client.SetAttribute ("DataRate", StringValue ("20Mbps"));
        client.SetAttribute ("PacketSize", UintegerValue (1024));
        client.SetAttribute ("OnTime", StringValue ("ns3::ConstantRandomVariable[Constant=1]"));
        client.SetAttribute ("OffTime", StringValue ("ns3::ConstantRandomVariable[Constant=0]"));

        ApplicationContainer appTemp = client.Install (remoteHost);
        clientApps.Add(appTemp);
        
        // Log traffic pattern
        uint32_t upfId = g_ueToUpfMap[i];
        std::stringstream trafficLog;
        trafficLog << "UE_" << i << " (IP=" << ueIps.GetAddress(i) << ") -> UPF_" << upfId 
                   << " | Traffic_Rate=20Mbps; Packet_Size=1024B";
        Simulator::Schedule(Seconds(0.5 + (i*0.01)), 
            &RcaLog, "TRAFFIC", "INFO", "DOWNLINK_TRAFFIC_INITIATED", trafficLog.str());
    }
    
    serverApps.Start (Seconds (0.5));
    clientApps.Start (Seconds (1.0));
    serverApps.Stop (Seconds (15.0));
    clientApps.Stop (Seconds (14.0));

    // ================= UPF FAILURE SCENARIO =================
    // Simulate high congestion on UPF 3 by inducing packet loss
    // Schedule the crash for UPF 3 (high congestion)
    Simulator::Schedule (Seconds (6.0), &StartUpfFailure, pgwToUpf3.Get (1)); // UPF 3 link
    
    // Schedule the recovery
    Simulator::Schedule (Seconds (10.0), &StopUpfFailure, pgwToUpf3.Get (1));

    // ================= RUN =================
    NS_LOG_UNCOND ("Starting 5G NR Simulation with RCA Logging...");
    NS_LOG_UNCOND ("Log file: 5g_rca_events.csv");

    Simulator::Stop (Seconds (15.0));
    Simulator::Run ();
    Simulator::Destroy ();

    rcaLogFile.close();
    return 0;
}