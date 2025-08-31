from flask import Flask, request, jsonify, send_file
from web3 import Web3
import json
import secrets
import logging
import hashlib
import os

app = Flask(__name__)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Connect to local Geth node
w3 = Web3(Web3.HTTPProvider('http://localhost:8545'))

# Load contract data
def load_contract():
    try:
        with open('contract.json', 'r') as f:
            contract_data = json.load(f)
        return w3.eth.contract(
            address=contract_data['address'],
            abi=contract_data['abi']
        )
    except Exception as e:
        logger.error(f"Error loading contract: {str(e)}")
        return None

# Dummy telemetry data
TELEMETRY_DATA = {
    'client1': {
        'vehicle_type': 'Mercedes-Benz S-Class',
        'speed': 65,
        'fuel_level': 75,
        'engine_temp': 90,
        'tire_pressure': {
            'front_left': 32,
            'front_right': 32,
            'rear_left': 32,
            'rear_right': 32
        },
        'location': {
            'latitude': 37.7749,
            'longitude': -122.4194
        },
        'maintenance': {
            'next_service': '2025-03-15',
            'oil_life': '60%',
            'brake_pad_wear': '85%'
        }
    },
    'client2': {
        'vehicle_type': 'Mercedes-Benz E-Class',
        'speed': 55,
        'fuel_level': 45,
        'engine_temp': 85,
        'tire_pressure': {
            'front_left': 31,
            'front_right': 31,
            'rear_left': 31,
            'rear_right': 31
        },
        'location': {
            'latitude': 40.7128,
            'longitude': -74.0060
        },
        'maintenance': {
            'next_service': '2025-02-28',
            'oil_life': '75%',
            'brake_pad_wear': '90%'
        }
    },
    'client3': {
        'vehicle_type': 'Mercedes-Benz GLE',
        'speed': 70,
        'fuel_level': 60,
        'engine_temp': 88,
        'tire_pressure': {
            'front_left': 35,
            'front_right': 35,
            'rear_left': 35,
            'rear_right': 35
        },
        'location': {
            'latitude': 34.0522,
            'longitude': -118.2437
        },
        'maintenance': {
            'next_service': '2025-04-10',
            'oil_life': '80%',
            'brake_pad_wear': '95%'
        }
    },
    'client4': {
        'vehicle_type': 'Mercedes-Benz G-Class',
        'speed': 45,
        'fuel_level': 85,
        'engine_temp': 87,
        'tire_pressure': {
            'front_left': 33,
            'front_right': 33,
            'rear_left': 33,
            'rear_right': 33
        },
        'location': {
            'latitude': 51.5074,
            'longitude': -0.1278
        },
        'maintenance': {
            'next_service': '2025-05-01',
            'oil_life': '90%',
            'brake_pad_wear': '92%'
        }
    }
}

# Add file verification functions
def calculate_file_hash(file_path):
    """Calculate SHA3 hash of a file"""
    sha3_hash = hashlib.sha3_256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha3_hash.update(chunk)
    return '0x' + sha3_hash.hexdigest()

@app.route('/get-nonce')
def get_nonce():
    """Generate a random nonce for request signing"""
    try:
        nonce = secrets.token_hex(32)
        return jsonify({'nonce': nonce})
    except Exception as e:
        logger.error(f"Error generating nonce: {str(e)}")
        return jsonify({'error': 'Failed to generate nonce'}), 500

@app.route('/mercedes/telemetry/<path:endpoint>')
def get_telemetry(endpoint):
    """Get telemetry data with blockchain-based access control"""
    try:
        # Get request headers
        nonce = request.headers.get('X-Nonce')
        signature = request.headers.get('X-Signature')
        
        if not nonce or not signature:
            return jsonify({'error': 'Missing nonce or signature'}), 400
            
        # Load contract
        contract = load_contract()
        if not contract:
            return jsonify({'error': 'Contract not loaded'}), 500
            
        # Get client number from endpoint
        client_num = endpoint.split('_')[0][-1]  # Extract number from 'client1_data'
        if not client_num or not client_num.isdigit():
            return jsonify({'error': 'Invalid endpoint format'}), 400
            
        client_name = f'client{client_num}'
        
        try:
            # Verify signature and access rights using smart contract (view function)
            result = contract.functions.validateAccess(
                nonce,
                bytes.fromhex(signature[2:] if signature.startswith('0x') else signature),
                f'/mercedes/telemetry/{endpoint}'
            ).call()
            
            if not result:
                return jsonify({'error': 'Access denied'}), 403
                
        except Exception as e:
            logger.error(f"Contract verification failed: {str(e)}")
            return jsonify({'error': 'Contract verification failed'}), 500
            
        # Return telemetry data for authorized client
        if client_name in TELEMETRY_DATA:
            return jsonify(TELEMETRY_DATA[client_name])
        else:
            return jsonify({'error': 'No data available for this client'}), 404
            
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/mercedes/files/<client_id>/<filename>', methods=['GET'])
def get_file(client_id, filename):
    """Serve files with blockchain verification"""
    try:
        # Get request headers
        nonce = request.headers.get('X-Nonce')
        signature = request.headers.get('X-Signature')
        version = request.headers.get('X-Version', '1')  # Default to version 1
        
        # Verify client has access
        endpoint = f'/mercedes/files/{client_id}/{filename}'
        contract = load_contract()
        
        if not contract:
            return jsonify({'error': 'Contract not loaded'}), 500
            
        try:
            result = contract.functions.validateAccess(
                nonce,
                bytes.fromhex(signature[2:] if signature.startswith('0x') else signature),
                endpoint
            ).call()
            
            if not result:
                return jsonify({'error': 'Access denied'}), 403
                
        except Exception as e:
            logger.error(f"Contract verification failed: {str(e)}")
            return jsonify({'error': 'Contract verification failed'}), 500
            
        # Get file path
        file_path = os.path.join('client_files', client_id, filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
            
        # Calculate file hash
        file_hash = calculate_file_hash(file_path)
        
        # Verify file hash on blockchain
        try:
            is_valid = contract.functions.verifyFileHash(
                Web3.to_checksum_address(request.headers.get('X-Client-Address')),
                filename,
                Web3.to_bytes(hexstr=file_hash),
                int(version)
            ).call()
            
            if not is_valid:
                return jsonify({'error': 'File verification failed'}), 400
                
        except Exception as e:
            logger.error(f"File verification failed: {str(e)}")
            return jsonify({'error': 'File verification failed'}), 500
            
        # If everything is valid, serve the file
        response = send_file(
            file_path,
            as_attachment=True,
            download_name=filename
        )
        
        # Add hash to response headers for client verification
        response.headers['X-File-Hash'] = file_hash
        response.headers['X-File-Version'] = version
        
        return response
        
    except Exception as e:
        logger.error(f"Error serving file: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)