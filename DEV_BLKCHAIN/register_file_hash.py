from web3 import Web3
import json
import os
from base_client import BaseClient

def calculate_file_hash(file_path):
    """Calculate SHA3 hash of a file"""
    from hashlib import sha3_256
    sha3_hash = sha3_256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha3_hash.update(chunk)
    return '0x' + sha3_hash.hexdigest()

def main():
    # Connect to local Geth node
    w3 = Web3(Web3.HTTPProvider('http://localhost:8545'))
    
    # Load contract data
    with open('contract.json', 'r') as f:
        contract_data = json.load(f)
    
    # Create contract instance
    contract = w3.eth.contract(
        address=contract_data['address'],
        abi=contract_data['abi']
    )
    
    # Get deployer account (first account, which deployed the contract)
    deployer = w3.eth.accounts[0]
    
    # Load client addresses
    with open('accounts.json', 'r') as f:
        accounts = json.load(f)
    
    # Register file hashes for all clients
    for client_name in ['client1', 'client2', 'client3', 'client4']:
        file_path = os.path.join('client_files', client_name, f'{client_name}_latest_update')
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # Create update file if it doesn't exist
        if not os.path.exists(file_path):
            with open(file_path, 'w') as f:
                f.write(f"""This is the latest update file for {client_name}.
Version: 1
Date: 2025-01-23
Changes:
- Updated telemetry system
- Improved fuel efficiency
- Enhanced safety features
""")
        
        # Calculate file hash
        file_hash = calculate_file_hash(file_path)
        client_address = accounts[client_name]['address']
        
        print(f"\nRegistering hash {file_hash} for {client_name}'s update file...")
        
        # Store the file hash in the contract
        tx_hash = contract.functions.storeFileHash(
            Web3.to_checksum_address(client_address),
            f'{client_name}_latest_update',
            Web3.to_bytes(hexstr=file_hash),
            1  # version 1
        ).transact({'from': deployer})
        
        # Wait for transaction to be mined
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        
        if receipt.status == 1:
            print(f"Successfully registered file hash for {client_name}!")
        else:
            print(f"Failed to register file hash for {client_name}!")

if __name__ == '__main__':
    main()
