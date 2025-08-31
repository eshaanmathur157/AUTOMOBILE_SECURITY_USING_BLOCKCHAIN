from web3 import Web3
import json
from eth_account import Account
import time
import os
from solcx import compile_source, install_solc

# Connect to local Geth node
w3 = Web3(Web3.HTTPProvider('http://localhost:8545'))

def create_client_account():
    """Create a new Ethereum account"""
    try:
        # Create new account using eth_account
        acct = Account.create()
        
        # Get the deployer account
        deployer = w3.eth.accounts[0]
        
        # Send some ETH to the new account
        tx_hash = w3.eth.send_transaction({
            'from': deployer,
            'to': acct.address,
            'value': w3.to_wei(1, 'ether'),
            'gas': 21000,
            'gasPrice': w3.eth.gas_price
        })
        w3.eth.wait_for_transaction_receipt(tx_hash)
        
        return {
            'address': acct.address,
            'private_key': acct.key.hex()
        }
    except Exception as e:
        print(f"Error creating account: {str(e)}")
        return None

def main():
    try:
        # Check connection
        if not w3.is_connected():
            raise Exception("Not connected to Ethereum node")

        # Get the deployer account (first account)
        deployer = w3.eth.accounts[0]
        print(f"Using deployer account: {deployer}")
        
        # Get initial balance
        balance = w3.eth.get_balance(deployer)
        print(f"Initial deployer balance: {w3.from_wei(balance, 'ether')} ETH")
        
        if balance == 0:
            print("Deployer account has no ETH. Make sure your Geth node is running in dev mode.")
            return

        # Create client accounts
        print("\nCreating client accounts...")
        clients = {}
        for i in range(1, 5):
            client_name = f'client{i}'
            account = create_client_account()
            if account:
                clients[client_name] = account
                print(f"Created {client_name} at {account['address']}")
            else:
                raise Exception(f"Failed to create account for {client_name}")

        # Define endpoint permissions
        endpoints = {
            'client1': '/mercedes/telemetry/client1_data,/mercedes/files/client1/client1_latest_update',  # Client1 can access both telemetry and files
            'client2': '/mercedes/telemetry/client2_data,/mercedes/files/client2/client2_latest_update',  # Client2 can access both telemetry and files
            'client3': '/mercedes/telemetry/client3_data,/mercedes/files/client3/client3_latest_update',  # Client3 can access both telemetry and files
            'client4': '/mercedes/telemetry/client4_data,/mercedes/files/client4/client4_latest_update'   # Client4 can access both telemetry and files
        }

        # Save client accounts
        with open('accounts.json', 'w') as f:
            json.dump(clients, f, indent=4)
            print("Client accounts saved to accounts.json")

        # Compile contract
        print("\nCompiling contract...")
        install_solc('0.8.0')
        
        with open('NonceValidator.sol', 'r') as file:
            contract_source = file.read()
        
        compiled_sol = compile_source(
            contract_source,
            output_values=['abi', 'bin'],
            solc_version='0.8.0'
        )
        contract_id, contract_interface = compiled_sol.popitem()
        bytecode = contract_interface['bin']
        abi = contract_interface['abi']

        # Create contract instance
        Contract = w3.eth.contract(abi=abi, bytecode=bytecode)

        # Prepare constructor arguments
        client_addresses = [clients[client]['address'] for client in clients]
        client_endpoints = [endpoints[client] for client in clients]

        # Deploy contract
        print("\nDeploying contract...")
        
        # Get nonce for deployer
        nonce = w3.eth.get_transaction_count(deployer)
        
        # Estimate gas
        gas_estimate = Contract.constructor(client_addresses, client_endpoints).estimate_gas({'from': deployer})
        print(f"Estimated gas: {gas_estimate}")
        
        # Build transaction
        transaction = Contract.constructor(client_addresses, client_endpoints).build_transaction({
            'from': deployer,
            'gas': gas_estimate,
            'gasPrice': w3.eth.gas_price,
            'nonce': nonce
        })
        
        # Send transaction
        tx_hash = w3.eth.send_transaction(transaction)
        print("Waiting for transaction to be mined...")
        tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        print(f"Contract deployed at: {tx_receipt.contractAddress}")

        # Save contract info
        contract_data = {
            'address': tx_receipt.contractAddress,
            'abi': abi
        }

        with open('contract.json', 'w') as f:
            json.dump(contract_data, f, indent=4)
            print("Contract data saved to contract.json")

        print("\nDeployment complete!")

        # Fund client accounts if needed
        for client_name, client_data in clients.items():
            balance = w3.eth.get_balance(client_data['address'])
            if balance == 0:
                tx_hash = w3.eth.send_transaction({
                    'from': w3.eth.accounts[0],
                    'to': client_data['address'],
                    'value': w3.to_wei(1, 'ether'),
                    'gas': 21000,
                    'gasPrice': w3.eth.gas_price
                })
                w3.eth.wait_for_transaction_receipt(tx_hash)
                print(f"Funded {client_name} with 1 ETH")

    except Exception as e:
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    main()