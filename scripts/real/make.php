<?php
// The same letter with programs in PHP, which many shops make their invoices with. It takes the text from the web page that make.py wrote.
error_reporting(E_ALL & ~E_DEPRECATED & ~E_WARNING & ~E_NOTICE);
[$_, $how, $name] = $argv;
require getenv('REAL_PHP') . '/vendor/autoload.php';
$html = file_get_contents('letter.html');
$plain = array_map('html_entity_decode', array_filter(array_map('trim', explode("\n", strip_tags(str_replace(['</h1>', '</p>', '</td>'], "\n", preg_replace('~<style>.*?</style>~s', '', $html)))))));
$latin = fn($s) => iconv('UTF-8', 'windows-1252//TRANSLIT', $s);
switch ($how) {
    case 'dompdf':
        $d = new Dompdf\Dompdf();
        $d->loadHtml($html);
        $d->render();
        file_put_contents($name, $d->output());
        break;
    case 'tcpdf':
    case 'tcpdf-own':
        $d = new TCPDF();
        $d->SetFont($how === 'tcpdf' ? 'dejavusans' : 'helvetica', '', 10);
        $d->AddPage();
        $d->writeHTML(preg_replace('~<style>.*?</style>~s', '', $html));
        file_put_contents($name, $d->Output('', 'S'));
        break;
    case 'mpdf':
        $d = new Mpdf\Mpdf(['tempDir' => sys_get_temp_dir() . '/mpdf']);
        $d->WriteHTML($html);
        $d->Output($name, 'F');
        break;
    default:
        $d = new FPDF();
        $d->AddPage();
        $d->SetFont('Times', '', 11);
        foreach ($plain as $l) {
            $d->MultiCell(0, 6, $latin($l), 0, 'J');
        }
        $d->Output('F', $name);
}
