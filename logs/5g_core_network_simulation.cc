/*
 * 5G Core Network (5GC) Complete Simulation
 * Models: UE, RAN, AMF, SMF, UPF, UDM, AUSF, NSSF, PCF, AF, DN
 * Includes all major interfaces: N1, N2, N3, N4, N6, N7, N8, N10, N11
 * RCA-Grade Logging for complete 5G CN analysis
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
#include <sstream>
#include <vector>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE ("5GCoreNetworkSimulation");

// =========================================================================
// Network Function Enumeration
// =========================================================================

enum NetworkFunction 
{
    UE_NF = 0,
    RAN_NF = 1,
    AMF_NF = 2,
    SMF_NF = 3,
    UPF_NF = 4,
    UDM_NF = 5,
    AUSF_NF = 6,
    NSSF_NF = 7,
    PCF_NF = 8,
    AF_NF = 9,
    DN_NF = 10
};

// =========================================================================
// 5G Interface Types
// =========================================================================

enum InterfaceType 
{
    N1_INT, N2_INT, N3_INT, N4_INT, N6_INT, N7_INT, N8_INT, 
    N10_INT, N11_INT, N12_INT, N15_INT, N22_INT
};

// =========================================================================
// 5G Procedures
// =========================================================================

enum Procedure 
{
    REGISTRATION,
    AUTHENTICATION,
    SESSION_EST,
    SLICE_SELECTION,
    POLICY_INSTALL,
    UE_TO_DN_DATA,
    ERROR_REPORT,
    RECOVERY
};

// =========================================================================
// Data Structures
// =========================================================================

struct UeContext 
{
    uint32_t ueId;
    uint64_t imsi;
    uint32_t teid;
    Ipv4Address ip;
    uint32_t upfId;
    uint32_t sliceId;
    std::string state;
    uint64_t registrationTime;
    uint64_t sessionStartTime;
};

struct NFContext 
{
    uint32_t nfId;
    NetworkFunction nfType;
    Ipv4Address ip;
    std::string name;
    bool isHealthy;
    uint64_t processingTime;
    uint64_t requestsProcessed;
    uint64_t requestsFailed;
};

// =========================================================================
// Global State
// =========================================================================

std::ofstream rcaLogFile;
std::ofstream messageTraceFile;
std::map<uint32_t, UeContext> g_ueContextMap;
std::map<uint32_t, NFContext> g_nfContextMap;
uint64_t g_totalMessages = 0;
uint64_t g_totalErrors = 0;
uint64_t g_totalLatency = 0;
std::map<std::string, uint64_t> g_procedureStats;
std::map<std::string, uint64_t> g_interfaceStats;

// =========================================================================
// Logging Functions
// =========================================================================

void 
RcaLog(std::string component, std::string severity, std::string event, std::string details) 
{
    if (rcaLogFile.is_open()) 
    {
        rcaLogFile << std::fixed << std::setprecision(9) << Simulator::Now().GetSeconds() << ","
                   << component << "," << severity << "," << event << "," << details << std::endl;
    }
    if (severity == "CRITICAL" || severity == "ALERT") 
    {
        NS_LOG_UNCOND("[" << severity << "] " << component << ": " << event << " - " << details);
    }
}

void 
MessageTrace(uint32_t srcNf, uint32_t dstNf, std::string interface, 
             std::string procedure, std::string status, std::string details) 
{
    g_totalMessages++;
    g_interfaceStats[interface]++;
    if (messageTraceFile.is_open()) 
    {
        messageTraceFile << std::fixed << std::setprecision(9) << Simulator::Now().GetSeconds() << ","
                         << srcNf << "," << dstNf << "," << interface << "," 
                         << procedure << "," << status << "," << details << std::endl;
    }
}

// =========================================================================
// 5G Procedure Simulators
// =========================================================================

void 
SimulateUeRegistration(uint32_t ueId, uint32_t sliceId) 
{
    RcaLog("UE", "INFO", "REG_REQUEST_INIT", "UE_ID=" + std::to_string(ueId));
    MessageTrace(UE_NF, RAN_NF, "N1", "REGISTRATION", "SENT", "UE_ID=" + std::to_string(ueId));
    RcaLog("RAN", "INFO", "REG_REQUEST_RCV", "UE_ID=" + std::to_string(ueId));
    
    MessageTrace(RAN_NF, AMF_NF, "N2", "REGISTRATION", "SENT", "UE_ID=" + std::to_string(ueId));
    RcaLog("AMF", "INFO", "REG_REQUEST_RCV", "UE_ID=" + std::to_string(ueId));
    
    MessageTrace(AMF_NF, NSSF_NF, "N22", "SLICE_SELECTION", "SENT", 
                "Slice_ID=" + std::to_string(sliceId));
    RcaLog("NSSF", "INFO", "SLICE_SELECTION", "Selected=" + std::to_string(sliceId));
    
    MessageTrace(AMF_NF, UDM_NF, "N8", "AUTHENTICATION", "SENT", "UE_ID=" + std::to_string(ueId));
    RcaLog("UDM", "INFO", "AUTH_REQUEST_RCV", "UE_ID=" + std::to_string(ueId));
    
    if (g_ueContextMap.count(ueId)) 
    {
        g_ueContextMap[ueId].state = "REGISTERED";
        g_ueContextMap[ueId].sliceId = sliceId;
    }
    g_procedureStats["REGISTRATION"]++;
}

void 
SimulateSessionEstablishment(uint32_t ueId, uint32_t upfId) 
{
    RcaLog("UE", "INFO", "SESSION_EST_REQUEST", "UE_ID=" + std::to_string(ueId));
    MessageTrace(UE_NF, RAN_NF, "N1", "SESSION_EST", "SENT", "UE_ID=" + std::to_string(ueId));
    RcaLog("RAN", "INFO", "PDU_SESSION_REQUEST_RCV", "UE_ID=" + std::to_string(ueId));
    
    MessageTrace(AMF_NF, SMF_NF, "N11", "SESSION_EST", "SENT", 
                 "UPF_ID=" + std::to_string(upfId));
    RcaLog("SMF", "INFO", "SESSION_EST_REQUEST_RCV", "UE_ID=" + std::to_string(ueId));
    
    MessageTrace(SMF_NF, UPF_NF, "N4", "SESSION_EST", "SENT", "TEID_Allocation");
    RcaLog("UPF", "INFO", "PFCP_SESSION_EST", "TEID=1000");

    if (g_ueContextMap.count(ueId)) 
    {
        g_ueContextMap[ueId].state = "SESSION_ACTIVE";
        g_ueContextMap[ueId].upfId = upfId;
    }
    g_procedureStats["SESSION_EST"]++;
}

void 
SimulateDataTransfer(uint32_t ueId, uint32_t upfId, uint32_t packets, uint32_t packetSize)
{
    for (uint32_t i = 0; i < packets; ++i) 
    {
        std::string pktStr = std::to_string(i);
        std::string ueStr = std::to_string(ueId);
        
        MessageTrace(RAN_NF, UPF_NF, "N3", "DATA_TRANSFER", "SENT", 
                     "UE_ID=" + ueStr + "; PKT=" + pktStr);
        
        MessageTrace(UPF_NF, DN_NF, "N6", "DATA_TRANSFER", "SENT", 
                     "UE_ID=" + ueStr + "; PKT=" + pktStr);
        
        MessageTrace(DN_NF, UPF_NF, "N6", "DATA_TRANSFER", "RECEIVED", 
                     "UE_ID=" + ueStr + "; PKT=" + pktStr);
        
        MessageTrace(UPF_NF, RAN_NF, "N3", "DATA_TRANSFER", "RECEIVED", 
                     "UE_ID=" + ueStr + "; PKT=" + pktStr);
    }
}

void 
SimulateNFFault(NetworkFunction nfType, uint32_t nfId, std::string faultType) 
{
    RcaLog("NF", "CRITICAL", "FAULT_DETECTED", "NF_ID=" + std::to_string(nfId) + "; Type=" + faultType);
    if (g_nfContextMap.count(nfId)) 
    {
        g_nfContextMap[nfId].isHealthy = false;
    }
    g_totalErrors++;
}

void 
SimulateNFRecovery(NetworkFunction nfType, uint32_t nfId) 
{
    RcaLog("NF", "INFO", "RECOVERY_COMPLETE", "NF_ID=" + std::to_string(nfId));
    if (g_nfContextMap.count(nfId)) 
    {
        g_nfContextMap[nfId].isHealthy = true;
    }
}

// =========================================================================
// Initialization & Statistics
// =========================================================================

void 
InitializeNetworkFunctions() 
{
    std::vector<std::string> nfNames;
    nfNames.push_back("UE");
    nfNames.push_back("RAN");
    nfNames.push_back("AMF");
    nfNames.push_back("SMF");
    nfNames.push_back("UPF");
    nfNames.push_back("UDM");
    nfNames.push_back("AUSF");
    nfNames.push_back("NSSF");
    nfNames.push_back("PCF");
    nfNames.push_back("AF");
    nfNames.push_back("DN");
    
    for (uint32_t i = 0; i < 11; ++i) 
    {
        NFContext ctx;
        ctx.nfId = i;
        ctx.nfType = (NetworkFunction)i;
        ctx.name = nfNames[i];
        ctx.isHealthy = true;
        ctx.processingTime = 0;
        ctx.requestsProcessed = 0;
        ctx.requestsFailed = 0;
        g_nfContextMap[i] = ctx;
        RcaLog(ctx.name, "INFO", "INITIALIZATION", "Status=ONLINE");
    }
}

void 
PrintStatistics() 
{
    NS_LOG_UNCOND("\n--- 5G CORE NETWORK SIMULATION STATISTICS ---");
    NS_LOG_UNCOND("Total Messages: " << g_totalMessages);
    NS_LOG_UNCOND("Total Errors: " << g_totalErrors);
    
    NS_LOG_UNCOND("\n--- Procedure Statistics ---");
    for (auto it = g_procedureStats.begin(); it != g_procedureStats.end(); ++it) 
    {
        NS_LOG_UNCOND(it->first << ": " << it->second);
    }
    
    NS_LOG_UNCOND("\n--- UE Status ---");
    for (auto it = g_ueContextMap.begin(); it != g_ueContextMap.end(); ++it) 
    {
        NS_LOG_UNCOND("UE" << it->first << ": " << it->second.state);
    }
}

// =========================================================================
// Main
// =========================================================================

int 
main(int argc, char *argv[]) 
{
    rcaLogFile.open("5g_core_network_events.csv");
    messageTraceFile.open("5g_message_trace.csv");
    rcaLogFile << "Timestamp,Component,Severity,Event,Details" << std::endl;
    messageTraceFile << "Timestamp,Source_NF,Dest_NF,Interface,Procedure,Status,Details" << std::endl;

    Time::SetResolution(Time::NS);
    InitializeNetworkFunctions();

    // Initialize UE contexts
    for (uint32_t i = 0; i < 10; ++i) 
    {
        UeContext ueCtx;
        ueCtx.ueId = i;
        ueCtx.imsi = 208930000000001 + i;
        ueCtx.teid = 1000 + i;
        
        std::ostringstream ipStream;
        ipStream << "7.0.0." << (i + 2);
        ueCtx.ip = Ipv4Address(ipStream.str().c_str());
        
        ueCtx.upfId = (i < 5) ? 0 : 1;
        ueCtx.sliceId = (i < 5) ? 1 : 2;
        ueCtx.state = "IDLE";
        ueCtx.registrationTime = 0;
        ueCtx.sessionStartTime = 0;
        g_ueContextMap[i] = ueCtx;
    }

    RcaLog("SYSTEM", "INFO", "SIMULATION_START", "5G_Core_Network_Simulation_Initialized");

    // Schedule Registration at T=0.5s
    for (uint32_t i = 0; i < 10; ++i) 
    {
        uint32_t slice = (i < 5) ? 1 : 2;
        Simulator::Schedule(Seconds(0.5), &SimulateUeRegistration, i, slice);
    }

    // Schedule Session Establishment at T=1.5s
    for (uint32_t i = 0; i < 10; ++i) 
    {
        uint32_t upf = (i < 5) ? 0 : 1;
        Simulator::Schedule(Seconds(1.5), &SimulateSessionEstablishment, i, upf);
    }

    // Schedule Data Transfer at T=3.0s
    for (uint32_t i = 0; i < 10; ++i) 
    {
        uint32_t upf = (i < 5) ? 0 : 1;
        Simulator::Schedule(Seconds(3.0), &SimulateDataTransfer, i, upf, 20, 1024);
    }

    // Schedule Failure and Recovery
    Simulator::Schedule(Seconds(5.0), &SimulateNFFault, UPF_NF, 4, "PACKET_PROCESSING_FAILURE");
    Simulator::Schedule(Seconds(7.0), &SimulateNFRecovery, UPF_NF, 4);

    // Print Statistics at T=9.5s
    Simulator::Schedule(Seconds(9.5), &PrintStatistics);

    NS_LOG_UNCOND("Starting 5G Core Network Simulation...");
    NS_LOG_UNCOND("Log files: 5g_core_network_events.csv, 5g_message_trace.csv");

    Simulator::Stop(Seconds(10.0));
    Simulator::Run();
    Simulator::Destroy();

    rcaLogFile.close();
    messageTraceFile.close();
    return 0;
}